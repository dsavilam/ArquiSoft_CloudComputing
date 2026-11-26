"""Renderiza los diagramas Mermaid (.mmd) a SVG vectoriales y compila Reporte y Presentación a PDF."""

from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.request


ROOT = Path(__file__).resolve().parents[2]
DIAGRAMS_DIR = ROOT / "docs" / "diagrams"
SOURCES_DIR = ROOT / "docs" / "sources"
DOCS_DIR = ROOT / "docs"

DIAGRAM_MAP = {
    "{{DIAGRAM_01}}": "01-high-level-architecture.mmd",
    "{{DIAGRAM_02}}": "02-c4-context.mmd",
    "{{DIAGRAM_03}}": "03-c4-container.mmd",
    "{{DIAGRAM_04}}": "04-c4-component-backend.mmd",
    "{{DIAGRAM_05}}": "05-c4-dynamic-deployment.mmd",
    "{{DIAGRAM_06}}": "06-c4-deployment.mmd",
    "{{DIAGRAM_07}}": "07-uml-packages-backend.mmd",
    "{{DIAGRAM_08}}": "08-uml-packages-worker.mmd",
    "{{DIAGRAM_09}}": "09-uml-packages-frontend.mmd",
    "{{DIAGRAM_10}}": "10-uml-packages-emulator-infra.mmd",
}


def find_browser() -> str:
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        shutil.which("msedge") or "",
        shutil.which("google-chrome") or "",
        shutil.which("chromium") or "",
    ]
    for path in candidates:
        if path and Path(path).exists():
            return path
    raise FileNotFoundError("No se encontró Microsoft Edge ni Google Chrome para exportar PDF.")


def render_mermaid_to_svg(mmd_path: Path, svg_path: Path) -> str:
    """Convierte un archivo .mmd a SVG vectorial vía Kroki API y guarda copia local en docs/diagrams/."""
    source = mmd_path.read_text(encoding="utf-8")
    req = urllib.request.Request(
        "https://kroki.io/mermaid/svg",
        data=source.encode("utf-8"),
        headers={
            "Content-Type": "text/plain; charset=utf-8",
            "User-Agent": "CloudDeployHub-PDFBuilder/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        svg_text = resp.read().decode("utf-8")
    svg_path.write_text(svg_text, encoding="utf-8")
    return svg_text


def namespace_svg(svg_text: str, prefix: str) -> str:
    """Aísla el ID raíz del SVG para evitar colisiones de CSS al incrustar varios SVG en el mismo HTML."""
    # Kroki/Mermaid usa id="container" o id="my-svg" o id="mermaid-..."
    m = re.search(r'<svg[^>]*\bid="([^"]+)"', svg_text)
    if m:
        orig_id = m.group(1)
        svg_text = svg_text.replace(f'id="{orig_id}"', f'id="{prefix}"')
        svg_text = svg_text.replace(f'#{orig_id}', f'#{prefix}')
    # Elimina declaración XML si existiera
    svg_text = re.sub(r'<\?xml[^>]*\?>', '', svg_text).strip()
    return svg_text


def ensure_all_svgs() -> dict[str, str]:
    svgs: dict[str, str] = {}
    for placeholder, filename in DIAGRAM_MAP.items():
        mmd_path = DIAGRAMS_DIR / filename
        svg_path = mmd_path.with_suffix(".svg")
        print(f"Renderizando {filename} -> {svg_path.name}...")
        raw_svg = render_mermaid_to_svg(mmd_path, svg_path)
        prefix = "diag-" + filename[:2]
        svgs[placeholder] = namespace_svg(raw_svg, prefix)
    return svgs


def render_html(template_path: Path, out_html: Path, svgs: dict[str, str]) -> None:
    content = template_path.read_text(encoding="utf-8")
    # Reemplaza contenedores .mermaid por .diagram-svg y elimina script de mermaid innecesario
    content = content.replace('class="mermaid"', 'class="diagram-svg"')
    content = re.sub(r'<script src="mermaid\.min\.js"></script>.*?</html>', '</body>\n</html>', content, flags=re.S)
    for placeholder, svg_markup in svgs.items():
        if placeholder in content:
            content = content.replace(placeholder, svg_markup)
    out_html.write_text(content, encoding="utf-8")


def export_pdf(browser: str, html_path: Path, pdf_path: Path) -> None:
    url = html_path.resolve().as_uri()
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--allow-file-access-from-files",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path.resolve()}",
        url,
    ]
    print(f"Generando {pdf_path.name} desde {html_path.name}...")
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0 or not pdf_path.exists():
        print(res.stdout)
        print(res.stderr, file=sys.stderr)
        raise RuntimeError(f"Error generando {pdf_path.name} (exit={res.returncode})")
    print(f"OK: {pdf_path} ({pdf_path.stat().st_size:,} bytes)")


def main() -> None:
    browser = find_browser()
    print(f"Navegador detectado: {browser}")
    svgs = ensure_all_svgs()

    report_html = SOURCES_DIR / "_compiled_reporte.html"
    pres_html = SOURCES_DIR / "_compiled_presentacion.html"

    try:
        render_html(SOURCES_DIR / "reporte.html", report_html, svgs)
        render_html(SOURCES_DIR / "presentacion.html", pres_html, svgs)

        export_pdf(browser, report_html, DOCS_DIR / "Reporte_CloudComputing_MultiCloud.pdf")
        export_pdf(browser, pres_html, DOCS_DIR / "Presentacion_CloudComputing_MultiCloud.pdf")
    finally:
        for tmp in (report_html, pres_html):
            if tmp.exists():
                tmp.unlink()


if __name__ == "__main__":
    main()
