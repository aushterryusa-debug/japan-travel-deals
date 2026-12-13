"""Build dedicated Hirayu Onsen + Miyama Ouan 27-hotel live audit page (public/hirayu.html)."""

from __future__ import annotations

from pathlib import Path


def write_hirayu_audit_html(project_root: Path) -> Path:
    """Copy dashboard/hirayu_template.html to public/hirayu.html for Firebase cleanUrls (/hirayu)."""
    tpl_path = project_root / "dashboard" / "hirayu_template.html"
    out_path = project_root / "public" / "hirayu.html"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(tpl_path.read_text(encoding="utf-8"), encoding="utf-8")
    return out_path
