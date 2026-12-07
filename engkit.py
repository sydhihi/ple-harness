"""Engineering verification helpers injected into the task container.

Written by the harness into the task workdir before the worker starts, so the
worker can `import engkit` in its calculation scripts. Purpose: kill the
classic engineering-agent failure modes -- unit errors, silent rounding,
single-path arithmetic mistakes, and deliverables that do not parse.
"""
import math

# --- units: minimal dimensional algebra over (length, mass, time, current, temp)
_BASE = {"m": (1, 0, 0, 0, 0), "kg": (0, 1, 0, 0, 0), "s": (0, 0, 1, 0, 0),
         "A": (0, 0, 0, 1, 0), "K": (0, 0, 0, 0, 1)}
_FACTORS = {  # unit -> (factor to SI, dims)
    "mm": (1e-3, _BASE["m"]), "cm": (1e-2, _BASE["m"]), "m": (1.0, _BASE["m"]),
    "km": (1e3, _BASE["m"]), "in": (0.0254, _BASE["m"]), "ft": (0.3048, _BASE["m"]),
    "g": (1e-3, _BASE["kg"]), "kg": (1.0, _BASE["kg"]), "t": (1e3, _BASE["kg"]),
    "lb": (0.45359237, _BASE["kg"]),
    "s": (1.0, _BASE["s"]), "min": (60.0, _BASE["s"]), "h": (3600.0, _BASE["s"]),
    "N": (1.0, (1, 1, -2, 0, 0)), "kN": (1e3, (1, 1, -2, 0, 0)),
    "Pa": (1.0, (-1, 1, -2, 0, 0)), "kPa": (1e3, (-1, 1, -2, 0, 0)),
    "MPa": (1e6, (-1, 1, -2, 0, 0)), "GPa": (1e9, (-1, 1, -2, 0, 0)),
    "J": (1.0, (2, 1, -2, 0, 0)), "kJ": (1e3, (2, 1, -2, 0, 0)),
    "W": (1.0, (2, 1, -3, 0, 0)), "kW": (1e3, (2, 1, -3, 0, 0)),
    "V": (1.0, (2, 1, -3, -1, 0)), "ohm": (1.0, (2, 1, -3, -2, 0)),
    "L": (1e-3, (3, 0, 0, 0, 0)), "m3": (1.0, (3, 0, 0, 0, 0)),
    "m2": (1.0, (2, 0, 0, 0, 0)), "mm2": (1e-6, (2, 0, 0, 0, 0)),
    "kNm": (1e3, (2, 1, -2, 0, 0)), "Nm": (1.0, (2, 1, -2, 0, 0)),
    "kN/m": (1e3, (0, 1, -2, 0, 0)), "kN/m2": (1e3, (-1, 1, -2, 0, 0)),
    "A": (1.0, _BASE["A"]), "K": (1.0, _BASE["K"]),
}


class Q:
    """A quantity with SI value and dimensions; arithmetic checks dimensions."""

    def __init__(self, value, unit=""):
        if unit:
            f, dims = _FACTORS[unit]
            self.v = float(value) * f
            self.dims = dims
        else:
            self.v = float(value)
            self.dims = (0, 0, 0, 0, 0)

    def to(self, unit):
        f, dims = _FACTORS[unit]
        assert dims == self.dims, f"unit mismatch: cannot express dims {self.dims} in {unit}"
        return self.v / f

    def _same(self, o):
        assert self.dims == o.dims, f"dimension mismatch: {self.dims} vs {o.dims}"

    def __add__(self, o):
        self._same(o); return Q(self.v + o.v)._with(self.dims)

    def __sub__(self, o):
        self._same(o); return Q(self.v - o.v)._with(self.dims)

    def __mul__(self, o):
        if isinstance(o, (int, float)):
            return Q(self.v * o)._with(self.dims)
        return Q(self.v * o.v)._with(tuple(a + b for a, b in zip(self.dims, o.dims)))

    __rmul__ = __mul__

    def __truediv__(self, o):
        if isinstance(o, (int, float)):
            return Q(self.v / o)._with(self.dims)
        return Q(self.v / o.v)._with(tuple(a - b for a, b in zip(self.dims, o.dims)))

    def _with(self, dims):
        self.dims = dims
        return self

    def __repr__(self):
        return f"Q({self.v:.6g} SI, dims={self.dims})"


def check_close(name, a, b, rtol=0.01):
    """Independent-recomputation gate: two paths to the same number must agree."""
    if abs(a - b) > rtol * max(1.0, abs(a), abs(b)):
        raise AssertionError(f"{name}: path A={a} vs path B={b} disagree (rtol {rtol})")
    return True


def sig(x, n=4):
    """Round to n significant figures for reporting (keep full precision internally)."""
    if x == 0:
        return 0.0
    return round(x, n - 1 - int(math.floor(math.log10(abs(x)))))


def validate_file(path):
    """Parse-check a deliverable by extension. Returns (ok, detail)."""
    import os
    if not os.path.exists(path):
        return False, "missing"
    ext = os.path.splitext(path)[1].lower()
    try:
        if ext == ".xlsx":
            try:
                import openpyxl
                wb = openpyxl.load_workbook(path, data_only=False)
                return True, f"xlsx sheets={wb.sheetnames}"
            except ImportError:
                import zipfile
                z = zipfile.ZipFile(path)
                ok = z.testzip() is None and "xl/workbook.xml" in z.namelist()
                return ok, "xlsx zip-structure (openpyxl unavailable)"
        if ext == ".pdf":
            data = open(path, "rb").read()
            return data[:4] == b"%PDF", f"pdf bytes={len(data)}"
        if ext == ".zip":
            import zipfile
            z = zipfile.ZipFile(path)
            return z.testzip() is None, f"zip entries={len(z.namelist())}"
        if ext in (".py",):
            compile(open(path).read(), path, "exec")
            return True, "python compiles"
        if ext in (".ifc",):
            head = open(path, "rb").read(200).decode("utf-8", "replace")
            return "ISO-10303" in head or "FILE_SCHEMA" in head, "ifc header"
        if ext in (".md", ".txt", ".csv", ".json", ".yaml", ".yml"):
            txt = open(path, encoding="utf-8", errors="strict").read()
            return len(txt) > 0, f"text chars={len(txt)}"
        return True, f"exists bytes={os.path.getsize(path)}"
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"
