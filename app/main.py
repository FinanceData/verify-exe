"""CLI 엔트리 — verify_exe <문서> [옵션] · verify_exe ui"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from . import config
from .ingest import IngestError
from .liner import LinerAuthError, LinerClient, LinerError
from .models import TYPE_KO, VERDICT_KO
from .pipeline import Options, run as run_pipeline

app = typer.Typer(add_completion=False, no_args_is_help=True, help="교안·보고서 최신화 팩트체크 에이전트 (VERIFY.exe)")
console = Console()
COLORS = {"VALID": "green", "CHANGED": "dark_orange", "UNVERIFIED": "grey62"}


@app.command()
def run(
    document: Path = typer.Argument(..., help="검수할 문서 (.md .txt .pdf)"),
    out: Path = typer.Option(Path("outputs"), "--out", help="결과 폴더"),
    as_of: str = typer.Option("", "--as-of", help=f"검수 기준일 YYYY-MM-DD (기본 오늘, 오프라인 재현은 {config.RECORDED_AS_OF})"),
    lang: str = typer.Option("ko", "--lang", help="검색 언어"),
    max_claims: int = typer.Option(40, "--max-claims", help="검증 건수 상한(비용·시간)"),
    max_results: int = typer.Option(8, "--max-results", help="Claim 당 검색 결과 수 (1~20)"),
    no_knowledge: bool = typer.Option(False, "--no-knowledge", help="모든 검색 include_knowledge=false (최저 비용)"),
    no_scholar: bool = typer.Option(False, "--no-scholar", help="학술 검색 생략"),
    concurrency: int = typer.Option(4, "--concurrency", help="동시 검증 수 (Scholar 는 2 req/s 로 별도 제한)"),
    dry_run: bool = typer.Option(False, "--dry-run", help="S1~S2 만 실행 (검색 비용 0)"),
    offline_cache: bool = typer.Option(False, "--offline-cache", help="캐시된 응답만으로 재현 (키 없이)"),
    model: str = typer.Option("", "--model", help="판정 모델 (기본 liner-gpt-router-1.0 · 저가 모드 openai/gpt-6-luna)"),
):
    """문서 1건을 검수해 outputs/<문서명>/ 에 리포트를 만든다."""
    settings = config.Settings.from_env()
    if model:
        settings.model = model
    if not settings.api_key and not offline_cache:
        console.print(f"[red]{config.MISSING_KEY_MESSAGE}[/red]")
        raise typer.Exit(1)

    opts = Options(out=out, as_of=as_of, lang=lang, max_claims=max_claims, max_results=max_results,
                   knowledge=not no_knowledge, scholar=not no_scholar, concurrency=concurrency,
                   dry_run=dry_run, offline_cache=offline_cache)

    def on_event(kind: str, data: dict) -> None:
        msg = data["msg"]
        if kind == "stage":
            console.rule(f"[bold cyan]{msg}")
        elif kind == "call":
            console.print(f"  [dim]↳ {msg}[/dim]")
        elif kind == "verdict":
            r = data["result"]
            console.print(f"  [{COLORS[r['verdict']]}]■ {r['claim_id']} {VERDICT_KO[r['verdict']]:<4}[/] "
                          f"{TYPE_KO[r['claim_type']]:<6} {r['text'][:60]}")
        elif kind == "error":
            console.print(f"  [red]{msg}[/red]")
        else:
            console.print(f"  {msg}")

    try:
        res = run_pipeline(document, opts, on_event=on_event, settings=settings)
    except IngestError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(2)
    except LinerAuthError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1)
    except LinerError as exc:  # 추출 단계 실패(모델명 오류 등) — 트레이스백 대신 원인만
        console.print(f"[red]Liner API 오류: {exc}[/red]")
        raise typer.Exit(4)

    if res.report and res.report.claims:
        t = Table(title="판정 요약", show_lines=False)
        for col in ("#", "유형", "판정", "신뢰도", "원문 → 수정안"):
            t.add_column(col)
        for r in res.report.claims:
            body = r.text if not r.proposed_text else f"{r.text}\n[green]→ {r.proposed_text}[/green]"
            t.add_row(r.claim_id, TYPE_KO[r.claim_type], f"[{COLORS[r.verdict]}]{VERDICT_KO[r.verdict]}[/]",
                      f"{r.confidence:.2f}", body)
        console.print(t)
    if res.aborted:
        console.print(f"[yellow]{res.aborted}[/yellow]")
    for name, p in res.paths.items():
        console.print(f"  [bold]{name:<14}[/bold] {p}")
    if res.aborted and not res.aborted.startswith("dry-run"):
        raise typer.Exit(3)


@app.command()
def balance():
    """Liner 크레딧 잔액 확인 (무료 엔드포인트)."""
    settings = config.Settings.from_env()
    try:
        client = LinerClient(settings)
        console.print(client.balance())
    except LinerAuthError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1)


@app.command()
def ui(port: int = typer.Option(8501, "--port", help="웹 화면 포트")):
    """브라우저에서 웹 화면을 연다."""
    # localhost 로만 연다 — 같은 네트워크의 다른 사람이 내 API 키로 검수하지 못하게
    cmd = [sys.executable, "-m", "streamlit", "run", str(config.UI_APP), "--server.address", "localhost",
           "--server.port", str(port), "--server.showEmailPrompt", "false", "--browser.gatherUsageStats", "false",
           "--client.toolbarMode", "minimal"]
    try:
        raise typer.Exit(subprocess.call(cmd))
    except KeyboardInterrupt:
        pass


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    # 'verify_exe 문서.md' 는 'verify_exe run 문서.md' 와 같다
    commands = {c.name or c.callback.__name__ for c in app.registered_commands}
    if len(sys.argv) > 1 and not sys.argv[1].startswith("-") and sys.argv[1] not in commands:
        sys.argv.insert(1, "run")
    app()


if __name__ == "__main__":
    main()
