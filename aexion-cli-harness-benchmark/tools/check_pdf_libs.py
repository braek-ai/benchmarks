"""Check which PDF libraries are available."""
import importlib

for name in ("reportlab", "fpdf", "weasyprint", "xhtml2pdf"):
    try:
        mod = importlib.import_module(name)
        ver = getattr(mod, "__version__", getattr(mod, "VERSION", "?"))
        print(f"OK   {name} {ver}")
    except Exception as e:
        print(f"MISS {name}: {type(e).__name__}")
