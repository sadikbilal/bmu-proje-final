"""Arayüzün ortak görünümü ve HTML bileşenleri (kart, rozet, karar bandı, adım listesi)."""

from html import escape
from typing import Any

import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500&display=swap');

:root {
  --ink: #0B1020; --muted: #5B6478; --line: #E6E8F0; --bg: #F5F6FB; --card: #FFFFFF;
  --brand: #5B5BF6; --brand-2: #8B5CF6; --ok: #10B981; --bad: #EF4444; --warn: #F59E0B;
}
html, body, [class*="css"], .stMarkdown, button, input, select, textarea, label {
  font-family: 'Plus Jakarta Sans', system-ui, sans-serif !important;
}
.stApp { background: radial-gradient(1200px 500px at 85% -10%, #E9E7FF 0%, transparent 60%),
         radial-gradient(900px 400px at -10% 10%, #E0F7FF 0%, transparent 55%), var(--bg); }
#MainMenu, footer, [data-testid="stDecoration"], [data-testid="stToolbar"] { display: none; }
header[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1240px; }

/* Kenar menüsü */
[data-testid="stSidebar"] { background: #0B1020; border-right: 1px solid #1C2340; }
[data-testid="stSidebar"] * { color: #C9CFE3 !important; }
[data-testid="stSidebarNav"] a { border-radius: 12px; margin: 2px 8px; padding: 8px 10px; }
[data-testid="stSidebarNav"] a[aria-current="page"] {
  background: linear-gradient(90deg, rgba(91,91,246,.35), rgba(139,92,246,.15));
}
[data-testid="stSidebarNav"] a[aria-current="page"] * { color: #fff !important; }

/* Başlık bandı */
.hero { position: relative; overflow: hidden; border-radius: 20px; padding: 22px 28px;
  background: linear-gradient(120deg, #1E293B 0%, #312E81 100%); color: #fff;
  box-shadow: 0 12px 28px -14px rgba(30,41,59,.45); margin-bottom: 18px; }
.hero:after { content: ""; position: absolute; right: -60px; top: -60px; width: 240px;
  height: 240px; border-radius: 50%; background: radial-gradient(circle, rgba(99,102,241,.35),
  transparent 65%); }
.hero .eyebrow { font-size: .7rem; letter-spacing: .16em; font-weight: 700; color: #A5B4FC; }
.hero h1 { color: #fff; font-size: 1.75rem; font-weight: 800; margin: 4px 0 4px; padding: 0;
  letter-spacing: -.02em; }
.hero p { margin: 0; color: #E0E7FF; font-size: .92rem; max-width: 720px; }
.hero .chips { margin-top: 16px; display: flex; gap: 8px; flex-wrap: wrap; position: relative;
  z-index: 1; }
.chip { display: inline-flex; align-items: center; gap: 6px; padding: 5px 12px;
  border-radius: 999px; font-size: .78rem; font-weight: 600; background: rgba(255,255,255,.1);
  border: 1px solid rgba(255,255,255,.18); color: #E0E7FF; }

/* Kartlar */
div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > div > div > .card-anchor) ,
div[data-testid="stVerticalBlockBorderWrapper"] {
  background: rgba(255,255,255,.85); backdrop-filter: blur(6px);
  border: 1px solid var(--line) !important; border-radius: 20px !important;
  box-shadow: 0 1px 2px rgba(16,24,40,.04), 0 12px 32px -18px rgba(16,24,40,.25);
}
.section-title { display: flex; align-items: center; gap: 10px; font-weight: 800;
  font-size: 1.05rem; color: var(--ink); margin: 2px 0 10px; }
.section-title .dot { width: 26px; height: 26px; border-radius: 8px; display: grid;
  place-items: center; color: #fff; font-size: .8rem;
  background: linear-gradient(135deg, var(--brand), var(--brand-2)); }

/* Soru kutusu */
.qbox { background: linear-gradient(180deg, #FFFFFF, #FAFAFF); border: 1px solid var(--line);
  border-radius: 18px; padding: 20px 22px; }
.qbox .qid { font-family: 'JetBrains Mono', monospace; font-size: .75rem; color: var(--brand);
  font-weight: 600; letter-spacing: .02em; }
.qbox .qtext { font-size: 1.06rem; line-height: 1.75; color: var(--ink); margin: 8px 0 14px;
  white-space: pre-wrap; }
.tag { display: inline-block; padding: 3px 10px; border-radius: 999px; font-size: .74rem;
  font-weight: 600; margin-right: 6px; background: #EEF0FF; color: #4338CA; }
.tag.gray { background: #F1F3F8; color: var(--muted); }

/* Karar bandı */
.verdict { display: flex; align-items: center; gap: 16px; border-radius: 18px;
  padding: 18px 20px; margin-bottom: 14px; border: 1px solid; }
.verdict .icon { width: 46px; height: 46px; border-radius: 14px; display: grid;
  place-items: center; font-size: 1.4rem; color: #fff; flex: none; }
.verdict .title { font-weight: 800; font-size: 1.2rem; }
.verdict .sub { color: var(--muted); font-size: .9rem; }
.verdict.ok { background: #ECFDF5; border-color: #A7F3D0; }
.verdict.ok .icon { background: var(--ok); } .verdict.ok .title { color: #047857; }
.verdict.bad { background: #FEF2F2; border-color: #FECACA; }
.verdict.bad .icon { background: var(--bad); } .verdict.bad .title { color: #B91C1C; }
.verdict.warn { background: #FFFBEB; border-color: #FDE68A; }
.verdict.warn .icon { background: var(--warn); } .verdict.warn .title { color: #B45309; }

/* Sayı kutuları */
.stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 16px; }
.stat { background: #fff; border: 1px solid var(--line); border-radius: 16px; padding: 14px 16px; }
.stat .k { font-size: .75rem; color: var(--muted); font-weight: 600; text-transform: uppercase;
  letter-spacing: .06em; }
.stat .v { font-size: 1.35rem; font-weight: 800; color: var(--ink); margin-top: 4px;
  font-family: 'JetBrains Mono', monospace; word-break: break-word; }

/* Adımlar */
.steps { counter-reset: s; list-style: none; padding: 0; margin: 6px 0 0; }
.steps li { counter-increment: s; position: relative; padding: 10px 14px 10px 50px;
  margin-bottom: 8px; background: #fff; border: 1px solid var(--line); border-radius: 14px;
  line-height: 1.6; color: #1F2937; }
.steps li:before { content: counter(s); position: absolute; left: 12px; top: 10px; width: 26px;
  height: 26px; border-radius: 8px; background: #EEF0FF; color: #4338CA; font-weight: 800;
  font-size: .8rem; display: grid; place-items: center; }
.restate { border-left: 4px solid var(--brand); background: #F5F5FF; padding: 10px 14px;
  border-radius: 0 12px 12px 0; color: #374151; margin: 4px 0 12px; }
.step-badge { margin-top: 6px; display: inline-flex; align-items: center; gap: 6px;
  font-size: .75rem; font-weight: 600; padding: 4px 10px; border-radius: 8px; }
.step-badge.ok { background: #ECFDF5; border: 1px solid #A7F3D0; color: #047857; }
.step-badge.err { background: #FEF2F2; border: 1px solid #FECACA; color: #B91C1C;
  font-family: 'JetBrains Mono', monospace; }
.reflection-card { border-radius: 14px; padding: 14px 16px; margin-bottom: 16px;
  border: 1px solid var(--line); }
.reflection-card.ok { background: #F0FDF4; border-color: #BBF7D0; color: #166534; }
.reflection-card.warn { background: #FFFBEB; border-color: #FDE68A; color: #92400E; }
.reflection-header { display: flex; align-items: center; justify-content: space-between;
  gap: 8px; font-weight: 700; font-size: .85rem; margin-bottom: 8px; }
.reflection-body { font-size: .85rem; line-height: 1.5; font-family: 'JetBrains Mono', monospace; }

/* Oylama */
.votes { display: grid; gap: 10px; }
.vote { display: flex; align-items: center; justify-content: space-between; gap: 12px;
  background: #fff; border: 1px solid var(--line); border-radius: 14px; padding: 12px 14px; }
.vote .m { font-weight: 700; color: var(--ink); }
.vote .a { font-family: 'JetBrains Mono', monospace; font-weight: 600; color: #312E81; }
.pill { padding: 3px 10px; border-radius: 999px; font-size: .74rem; font-weight: 700; }
.pill.ok { background: #D1FAE5; color: #047857; } .pill.bad { background: #FEE2E2; color: #B91C1C; }
.pill.warn { background: #FEF3C7; color: #B45309; }
.empty { text-align: center; padding: 48px 20px; color: var(--muted); }
.empty .big { font-size: 2.4rem; }

/* Girdi öğeleri */
[data-baseweb="select"] > div { border-radius: 12px !important; background: #fff !important;
  border-color: var(--line) !important; }
.stButton > button { border-radius: 14px; font-weight: 700; padding: .7rem 1rem;
  transition: transform .12s ease, box-shadow .12s ease; }
.stButton > button[kind="primary"] { border: none;
  background: linear-gradient(120deg, var(--brand), var(--brand-2));
  box-shadow: 0 14px 28px -14px rgba(91,91,246,.9); }
.stButton > button[kind="primary"]:hover { transform: translateY(-1px); }
[data-testid="stSegmentedControl"] button, [data-testid="stRadio"] label { font-weight: 600; }
[data-testid="stMetric"] { background: #fff; border: 1px solid var(--line); border-radius: 16px;
  padding: 14px 16px; }
[data-testid="stAlert"] { border-radius: 14px; }
[data-testid="stExpander"] { border-radius: 14px; border-color: var(--line); background: #fff; }
h2, h3 { font-weight: 800 !important; letter-spacing: -.01em; }
</style>
"""


def apply() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def hero(title: str, subtitle: str, chips: list[str] | None = None) -> None:
    badges = "".join(f'<span class="chip">{escape(c)}</span>' for c in chips or [])
    html(
        '<div class="hero"><div class="eyebrow">BİLGİSAYAR MÜHENDİSLİĞİ UYGULAMALARI</div>'
        f"<h1>{escape(title)}</h1><p>{escape(subtitle)}</p>"
        f'<div class="chips">{badges}</div></div>'
    )


def section(number: str, title: str) -> None:
    html(f'<div class="section-title"><span class="dot">{number}</span>{escape(title)}</div>')


def question_box(qid: str, text: str, tags: list[str], note: str) -> None:
    pills = "".join(f'<span class="tag">{escape(t)}</span>' for t in tags)
    html(
        f'<div class="qbox"><div class="qid">{escape(qid)}</div>'
        f'<div class="qtext">{escape(text)}</div>{pills}'
        f'<span class="tag gray">{escape(note)}</span></div>'
    )


def verdict(kind: str, title: str, sub: str) -> None:
    icon = {"ok": "✓", "bad": "✕", "warn": "!"}[kind]
    html(
        f'<div class="verdict {kind}"><div class="icon">{icon}</div><div>'
        f'<div class="title">{escape(title)}</div><div class="sub">{escape(sub)}</div></div></div>'
    )


def stats(items: list[tuple[str, str]]) -> None:
    cells = "".join(
        f'<div class="stat"><div class="k">{escape(k)}</div><div class="v">{escape(v)}</div></div>'
        for k, v in items
    )
    html(f'<div class="stats">{cells}</div>')


def steps(
    restatement: str | None,
    items: list[str],
    step_verification: Any = None,
    reflection: Any = None,
) -> None:
    head = f'<div class="restate">{escape(restatement)}</div>' if restatement else ""

    refl_html = ""
    if reflection and getattr(reflection, "triggered", False):
        is_ok = reflection.fixed_final_answer or reflection.fixed_step_error
        cls = "ok" if is_ok else "warn"
        badge_txt = "✓ DÜZELTME BAŞARILI" if is_ok else "⚡ DÜZELTME DENENDİ"
        orig = escape(reflection.original_answer or "—")
        corr = escape(reflection.corrected_answer or "—")
        critique = escape(reflection.critique or "")
        refl_html = (
            f'<div class="reflection-card {cls}">'
            f'<div class="reflection-header">'
            f'<span><span class="pill {cls}">{badge_txt}</span> '
            f"Sembolik Geri Bildirimle Kendi Kendini Düzeltme (Self-Correction)</span>"
            f'<span style="opacity:0.75; font-size:0.75rem;">{reflection.elapsed_ms:.0f} ms</span>'
            f"</div>"
            f'<div class="reflection-body">'
            f'İlk Yanıt: <span style="text-decoration: line-through; opacity: 0.8;">'
            f"{orig}</span> ➔ "
            f'<b style="color: #4338CA;">Düzeltilen Yanıt: {corr}</b>'
            f"</div>"
            f'<details style="margin-top: 8px; cursor: pointer; font-size: 0.75rem;">'
            f'<summary style="font-weight: 600;">Modele iletilen sembolik eleştiri ⌄</summary>'
            f'<pre style="margin-top: 4px; padding: 8px; background: rgba(255,255,255,0.85); '
            f'border-radius: 8px; font-size: 0.75rem; white-space: pre-wrap;">{critique}</pre>'
            f"</details>"
            f"</div>"
        )

    rows = []
    sv_steps = getattr(step_verification, "steps", None) or []
    for i, s in enumerate(items):
        badge = ""
        if i < len(sv_steps):
            step_v = sv_steps[i]
            if step_v.status in ("calculation_error", "inequality_error"):
                title = (
                    "Eşitsizlik Hatası" if step_v.status == "inequality_error" else "Hesap Hatası"
                )
                err_parts = [
                    f"{escape(c.lhs)} ({escape(c.lhs_val)}) {escape(c.op)} {escape(c.rhs_val)}"
                    for c in getattr(step_v, "checks", [])
                    if not c.is_valid
                ]
                err_details = ", ".join(err_parts)
                badge = f'<div class="step-badge err">⚠️ {title}: {err_details}</div>'
            elif step_v.status == "verified":
                badge = '<div class="step-badge ok">✓ Sembolik bağıntı doğrulandı</div>'
        rows.append(f"<li><div>{escape(s)}</div>{badge}</li>")

    rows_html = "".join(rows)
    html(f'{refl_html}{head}<ol class="steps">{rows_html}</ol>')


def votes(rows: list[tuple[str, str, str, str]]) -> None:
    """(model, cevap, rozet türü, rozet metni) satırları."""
    body = "".join(
        f'<div class="vote"><span class="m">{escape(m)}</span>'
        f'<span class="a">{escape(a)}</span><span class="pill {k}">{escape(t)}</span></div>'
        for m, a, k, t in rows
    )
    html(f'<div class="votes">{body}</div>')


def empty(icon: str, text: str) -> None:
    html(f'<div class="empty"><div class="big">{icon}</div>{escape(text)}</div>')
