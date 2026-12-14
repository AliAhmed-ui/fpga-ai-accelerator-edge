"""Tiny SVG helper shared by make_diagrams.py: one palette, one font, one arrow style."""

from xml.sax.saxutils import escape

FONT = "Helvetica, Arial, sans-serif"
MONO = "SFMono-Regular, Consolas, 'Liberation Mono', monospace"

# kind -> (stroke, fill). Same meaning in every diagram (see legend()).
KINDS = {
    "cpu":   ("#1d4ed8", "#eff6ff"),   # MicroBlaze / software running on it
    "accel": ("#c2410c", "#fff7ed"),   # CGRA4ML accelerator (generated RTL)
    "mem":   ("#15803d", "#f0fdf4"),   # memories and memory controllers
    "ic":    ("#475569", "#f8fafc"),   # interconnect, FIFOs, adapters
    "ext":   ("#7c3aed", "#f5f3ff"),   # off-chip / board / host PC
    "sw":    ("#0f766e", "#f0fdfa"),   # PC-side tools and files
    "note":  ("#94a3b8", "#ffffff"),
    "group": ("#cbd5e1", "#fbfdff"),
}
# arrow kind -> (colour, dash)
LINES = {
    "data": ("#1f2937", None),       # AXI4 / AXI-Stream data
    "ctrl": ("#1d4ed8", "6 4"),      # AXI4-Lite control / register access
    "clk":  ("#b45309", "2 3"),      # clocks
    "flow": ("#0f766e", None),       # tool flow / file flow
}


class Svg:
    def __init__(self, width, height, title):
        self.w, self.h = width, height
        self.parts = []
        self.title = title

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, size=13, weight="normal", anchor="middle", color="#111827", mono=False, italic=False):
        style = ' font-style="italic"' if italic else ""
        self.add(f'<text x="{x}" y="{y}" font-family="{MONO if mono else FONT}" font-size="{size}" '
                 f'font-weight="{weight}" text-anchor="{anchor}" fill="{color}"{style}>{escape(s)}</text>')

    def box(self, x, y, w, h, title, lines=(), kind="ic", title_size=13, line_size=11, radius=6, dashed=False):
        stroke, fill = KINDS[kind]
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" '
                 f'stroke="{stroke}" stroke-width="1.6"{dash}/>')
        n = 1 + len(lines)
        block = title_size + 4 + len(lines) * (line_size + 4)
        ty = y + (h - block) / 2 + title_size
        if title:
            self.text(x + w / 2, ty, title, size=title_size, weight="bold", color=stroke)
        for i, line in enumerate(lines):
            self.text(x + w / 2, ty + 4 + (i + 1) * (line_size + 4), line, size=line_size, color="#334155")
        return (x, y, w, h)

    def group(self, x, y, w, h, label, kind="group"):
        stroke, fill = KINDS[kind]
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" '
                 f'stroke="{stroke}" stroke-width="1.4" stroke-dasharray="7 5"/>')
        self.text(x + 12, y + 18, label, size=12, weight="bold", anchor="start", color="#475569")

    def line(self, pts, kind="data", label=None, label_at=0.5, both=False, width=1.8, label_dy=-6, label_anchor="middle"):
        color, dash = LINES[kind]
        d = "M " + " L ".join(f"{x},{y}" for x, y in pts)
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        start = f' marker-start="url(#a-{kind})"' if both else ""
        self.add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}"{dash_attr}'
                 f' marker-end="url(#a-{kind})"{start}/>')
        if label:
            # label at a fraction of the longest segment
            segs = list(zip(pts, pts[1:]))
            (x1, y1), (x2, y2) = max(segs, key=lambda s: abs(s[1][0] - s[0][0]) + abs(s[1][1] - s[0][1]))
            lx, ly = x1 + (x2 - x1) * label_at, y1 + (y2 - y1) * label_at
            self.text(lx, ly + label_dy, label, size=10.5, color=color, anchor=label_anchor)

    def legend(self, x, y, items):
        """items: list of ('box', kind, text) or ('line', kind, text)."""
        cx = x
        for typ, kind, label in items:
            if typ == "box":
                stroke, fill = KINDS[kind]
                self.add(f'<rect x="{cx}" y="{y - 10}" width="16" height="12" rx="2" fill="{fill}" stroke="{stroke}" stroke-width="1.4"/>')
                cx += 22
            else:
                color, dash = LINES[kind]
                dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
                self.add(f'<path d="M {cx},{y - 4} L {cx + 26},{y - 4}" stroke="{color}" stroke-width="1.8"{dash_attr} marker-end="url(#a-{kind})"/>')
                cx += 34
            self.text(cx, y, label, size=11, anchor="start", color="#334155")
            cx += 7.0 * len(label) + 18

    def render(self):
        markers = "".join(
            f'<marker id="a-{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
            f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>'
            for k, (c, _) in LINES.items())
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" '
                f'height="{self.h}" role="img" aria-label="{escape(self.title)}">'
                f'<title>{escape(self.title)}</title><defs>{markers}</defs>'
                f'<rect x="0" y="0" width="{self.w}" height="{self.h}" fill="#ffffff"/>')
        return head + "\n".join(self.parts) + "</svg>\n"
