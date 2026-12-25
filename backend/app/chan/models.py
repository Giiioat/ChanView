from datetime import date
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Direction(str, Enum):
    UP = "up"
    DOWN = "down"


class FractalKind(str, Enum):
    TOP = "top"
    BOTTOM = "bottom"


class FractalStatus(str, Enum):
    PROVISIONAL = "provisional"
    CONFIRMED = "confirmed"


class PenDirection(str, Enum):
    UP = "up"
    DOWN = "down"


class PenStatus(str, Enum):
    PROVISIONAL = "provisional"
    CONFIRMED = "confirmed"


class NormalizedKline(BaseModel):
    """A price range formed from one or more consecutive raw klines."""

    model_config = ConfigDict(frozen=True)

    high: Decimal
    low: Decimal
    direction: Direction | None = None
    start_raw_index: int = Field(ge=0)
    end_raw_index: int = Field(ge=0)
    start_date: date
    end_date: date
    raw_count: int = Field(ge=1)

    @model_validator(mode="after")
    def validate_range_metadata(self):
        if self.high < self.low:
            raise ValueError("high must be >= low")
        if self.end_raw_index < self.start_raw_index:
            raise ValueError("end_raw_index must be >= start_raw_index")
        if self.raw_count != self.end_raw_index - self.start_raw_index + 1:
            raise ValueError("raw_count must match the inclusive raw index range")
        if self.end_date < self.start_date:
            raise ValueError("end_date must be >= start_date")
        return self


class NormalizationResult(BaseModel):
    """Normalized bars plus the direction-bootstrap status."""

    model_config = ConfigDict(frozen=True)

    bars: tuple[NormalizedKline, ...]
    direction_initialized: bool
    initial_direction: Direction | None = None


class Fractal(BaseModel):
    """A three-bar local extremum on normalized klines."""

    model_config = ConfigDict(frozen=True)

    kind: FractalKind
    center_index: int = Field(ge=1)
    left_index: int = Field(ge=0)
    right_index: int = Field(ge=2)
    center_start_raw_index: int = Field(ge=0)
    center_end_raw_index: int = Field(ge=0)
    center_start_date: date
    center_end_date: date
    high: Decimal
    low: Decimal
    status: FractalStatus
    confirmation_index: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_fractal_metadata(self):
        if self.left_index != self.center_index - 1:
            raise ValueError("left_index must immediately precede center_index")
        if self.right_index != self.center_index + 1:
            raise ValueError("right_index must immediately follow center_index")
        if self.center_end_raw_index < self.center_start_raw_index:
            raise ValueError("center raw index range is invalid")
        if self.center_end_date < self.center_start_date:
            raise ValueError("center date range is invalid")
        if self.high < self.low:
            raise ValueError("fractal high must be >= low")
        if self.status is FractalStatus.PROVISIONAL:
            if self.confirmation_index is not None:
                raise ValueError("provisional fractal cannot have confirmation_index")
        elif self.confirmation_index != self.right_index + 1:
            raise ValueError("confirmed fractal confirmation_index must close right bar")
        return self


class Pen(BaseModel):
    """A stroke connecting two opposite, valid fractal endpoints."""

    model_config = ConfigDict(frozen=True)

    direction: PenDirection
    start_fractal_index: int = Field(ge=0)
    end_fractal_index: int = Field(ge=0)
    start_center_index: int = Field(ge=1)
    end_center_index: int = Field(ge=1)
    start_kind: FractalKind
    end_kind: FractalKind
    start_price: Decimal
    end_price: Decimal
    start_raw_start_index: int = Field(ge=0)
    start_raw_end_index: int = Field(ge=0)
    end_raw_start_index: int = Field(ge=0)
    end_raw_end_index: int = Field(ge=0)
    start_date: date
    end_date: date
    status: PenStatus
    confirmation_index: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_pen(self):
        if self.end_fractal_index <= self.start_fractal_index:
            raise ValueError("pen end fractal must follow start fractal")
        if self.end_center_index - self.start_center_index < 4:
            raise ValueError("pen endpoints must be at least 4 normalized bars apart")
        if self.start_raw_end_index < self.start_raw_start_index:
            raise ValueError("start fractal raw range is invalid")
        if self.end_raw_end_index < self.end_raw_start_index:
            raise ValueError("end fractal raw range is invalid")
        if self.end_date < self.start_date:
            raise ValueError("pen end date must not precede start date")
        if self.start_kind is FractalKind.BOTTOM:
            if self.end_kind is not FractalKind.TOP or self.direction is not PenDirection.UP:
                raise ValueError("bottom-to-top pen must have UP direction")
            if self.end_price <= self.start_price:
                raise ValueError("UP pen end_price must be greater than start_price")
        elif self.start_kind is FractalKind.TOP:
            if self.end_kind is not FractalKind.BOTTOM or self.direction is not PenDirection.DOWN:
                raise ValueError("top-to-bottom pen must have DOWN direction")
            if self.end_price >= self.start_price:
                raise ValueError("DOWN pen end_price must be less than start_price")
        else:
            raise ValueError("unsupported pen start fractal kind")
        if self.status is PenStatus.PROVISIONAL:
            if self.confirmation_index is not None:
                raise ValueError("provisional pen cannot have confirmation_index")
        elif self.confirmation_index is None:
            raise ValueError("confirmed pen requires confirmation_index")
        return self
