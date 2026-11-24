"""CLI 엔트리 — python -m app.main run <문서> [옵션]"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from . import config
from .ingest import IngestError
from .liner import LinerAuthError, LinerClient, LinerError
from .models import TYPE_KO, VERDICT_KO
from .pipeline import Options, run as run_pipeline

app = typer.Typer(add_completion=False, help="교안·보고서 최신화 팩트체크 에이전트 (VERIFY.exe)")
console = Console()
COLORS = {"VALID": "green", "CHANGED": "dark_orange", "UNVERIFIED": "grey62"}


@app.command()
def run(
    document: Path = typer.Argument(..., help="검수할 문서 (.md .txt .pdf)"),
    out: Path = typer.Option(Path("outputs"), "--out", help="결과 폴더"),
    as_of: str = typer.Option(date.today().isoformat(), "--as-of", help="검수 기준일 (YYYY-MM-DD)"),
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
    if offline_cache and not any(settings.cache_dir.rglob("*.json")):
        settings.cache_dir = config.ROOT / "examples" / "cache"  # 동봉된 실측 응답(2026-11-24)으로 재현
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


if __name__ == "__main__":
    if sys.platform == "win32":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    app()
