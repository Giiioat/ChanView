"""Data models. Raw bars are preserved; normalization creates derived records."""
from dataclasses import dataclass, field
from typing import Optional

@dataclass(frozen=True)
class Bar:
    index: int            # 0-based position in the loaded series
    time: str             # ISO-ish label from source, kept verbatim
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0
    closed: bool = True   # False = still-forming (realtime) bar, excluded from structure confirmation (spec 11.3)

    def __post_init__(self):
        # Hard structural invariant only. OHLC interval consistency
        # (open/close within [low, high]) is intentionally NOT enforced here:
        # Bar is a data carrier used by parsers before cleaning, and
        # clean_bars() (sources.py) centralizes that validation for external
        # data, dropping inconsistent rows instead of crashing construction.
        # (CR-004: removed the former no-op `or True` check; see
        # tests/reviews/CR-000-response.md.)
        if self.high < self.low:
            raise ValueError(f"bar {self.index}: high < low")

@dataclass
class NormBar:
    """K线 after inclusion processing (《教你》62/65课)."""
    high: float
    low: float
    start_idx: int        # first raw bar index merged into this bar
    end_idx: int          # last raw bar index merged into this bar
    direction: str = "up" # direction relative to previous NormBar

    @property
    def mid_idx(self):
        return self.end_idx  # right edge: bar is only known once it ends

@dataclass
class Fractal:
    kind: str             # "top" | "bottom"
    price: float          # top: highest high; bottom: lowest low
    norm_idx: int         # index into normalized series (chart position)
    chart_idx: int        # raw bar index used for chart x (end of middle bar)
    confirm_idx: int      # raw bar index when fractal becomes known (right bar end)

@dataclass
class Pen:
    direction: str        # "up" | "down"
    start_idx: int        # index into fractal-point list (pen endpoints)
    start_price: float
    end_price: float
    start_chart_idx: int
    end_chart_idx: int
    start_confirm_idx: int
    end_confirm_idx: int
    start_norm_idx: int
    end_norm_idx: int
    # CR-007 diagnostic (user ruling 2026-12-30): high/low stay ENDPOINT-based
    # (Lesson 65/67 pen interval = its two fractal endpoint prices). The
    # covered-normalized-bar envelope is recorded separately for diagnostics
    # only; it never feeds feature elements, segment extrema or centers.
    # env_high/env_low default to the endpoint interval (synthetic pens).
    env_high: float = 0.0
    env_low: float = 0.0
    # CR-007 provenance (user ruling 2026-12-30, CR-003-response P3甲):
    # ALL normalized-bar indices attaining env_high / env_low (inclusive of
    # endpoint bars), so repeated equal extremes lose no position.
    # Diagnostic only; never feeds structural decisions.
    env_high_norm_idxs: tuple = ()
    env_low_norm_idxs: tuple = ()

    @property
    def high(self): return max(self.start_price, self.end_price)
    @property
    def low(self): return min(self.start_price, self.end_price)
    @property
    def envelope_high(self): return self.env_high or self.high
    @property
    def envelope_low(self): return self.env_low or self.low
    @property
    def has_inside_extreme(self) -> bool:
        """True when an interior normalized bar exceeds an endpoint price."""
        return self.envelope_high > self.high or self.envelope_low < self.low
    @property
    def amplitude(self): return abs(self.end_price - self.start_price)
    @property
    def bar_range(self): return (self.start_chart_idx, self.end_chart_idx)

@dataclass
class Segment:
    direction: str        # "up" | "down"
    pen_start: int
    pen_end: int          # inclusive, index into pen list
    start_price: float
    end_price: float
    start_chart_idx: int
    end_chart_idx: int
    confirm_idx: int      # bar index at which this segment's end is confirmed
    confirmed: bool = True
    gap: bool = False     # formed by a single discontinuous pen (lesson 64)
    peak_price: float = 0.0    # true extreme across pens (78课: 古怪线段标准化看实际区间)
    trough_price: float = 0.0

    @property
    def high(self): return self.peak_price or max(self.start_price, self.end_price)
    @property
    def low(self):
        if self.trough_price: return self.trough_price
        return min(self.start_price, self.end_price)
    @property
    def amplitude(self): return abs(self.end_price - self.start_price)

@dataclass
class Center:
    cid: int
    zd: float             # lower bound of center zone
    zg: float             # upper bound of center zone
    seg_start: int
    seg_end: int          # inclusive, index into segment list
    form_direction: str   # direction of Z segments (A/C)
    gg: float = 0.0
    g: float = 0.0
    d: float = 0.0
    dd: float = 0.0
    level: int = 0        # 0 = chart level; 1 = generated higher-level (expansion) center
    relation_to_prev: str = ""  # first | trend_up | trend_down | expansion (thesis 20, theorem 2)
    prev_cid: object = None     # cid of previous same-level center

    @property
    def interval(self): return (self.zd, self.zg)

@dataclass
class Signal:
    kind: str             # divergence_top/bottom, buy1/sell1, buy2/sell2, buy3/sell3, pan_divergence...
    side: str             # "buy" | "sell" | "info"
    price: float
    chart_idx: int        # where the point sits on chart
    confirm_idx: int      # when it becomes knowable (no look-ahead)
    title: str
    evidence: list = field(default_factory=list)
    level: str = "segment"
    seg_index: Optional[int] = None   # segment index this signal belongs to (for nesting)
