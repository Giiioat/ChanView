"""股票信息获取（独立模块），只依赖 Python 标准库。

把原来散落在 ``chan_tools.ashare`` / ``chan_tools.providers`` 里的
「代码规整 + 名称获取 + 实时行情字段」整理成一个可直接复用的文件。

    >>> from giao.stock_info import stock_info, normalize_code
    >>> info = stock_info("002466")
    >>> info["code"], info["name"], info["price"]
    ('002466', '天齐锂业', 32.11)

数据源：腾讯实时行情 ``https://qt.gtimg.cn/q=<sym>``，字段按腾讯 qt 协议解析。
仅用于查询股票基本信息/实时快照，不涉及 K 线历史与缠论计算。
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, asdict
from typing import Any, Dict, Optional, Tuple

__all__ = [
    "StockInfo",
    "StockInfoError",
    "normalize_code",
    "parse_qt_quote",
    "fetch_quote",
    "stock_info",
    "stock_name",
]

_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
_QT_URL = "https://qt.gtimg.cn/q={sym}"


class StockInfoError(Exception):
    """股票信息获取失败。"""


# --------------------------------------------------------------------- 代码规整
def normalize_code(code: str) -> Tuple[str, str, str]:
    """把各种写法规整为 ``(纯代码, 市场大写, 腾讯符号)``。

    支持 ``600519`` / ``sh600519`` / ``SH.600519`` / ``600519.SH``。
    纯数字按首位推断：6/9 → 沪，4/8 → 北交所，其余 → 深。
    带前缀时以前缀为准（``000001`` 是平安银行，``sh000001`` 是上证指数）。
    """
    if not code or not isinstance(code, str) or not code.strip():
        raise StockInfoError("股票代码不能为空")

    raw = code.strip()
    market: Optional[str] = None

    m = re.match(r"^(sh|sz|bj)[.\-_]?(\d{6})$", raw, re.IGNORECASE)
    if m:
        market, digits = m.group(1).lower(), m.group(2)
    else:
        m = re.match(r"^(\d{6})[.\-_]?(sh|sz|bj)$", raw, re.IGNORECASE)
        if m:
            digits, market = m.group(1), m.group(2).lower()
        elif re.match(r"^\d{6}$", raw):
            digits = raw
        else:
            raise StockInfoError(
                f"无法识别的股票代码：{code!r}，应形如 600519 / sh600519 / 000001.SZ"
            )

    if market is None:
        if digits[0] in "69":
            market = "sh"
        elif digits[0] in "48":
            market = "bj"
        else:
            market = "sz"

    return digits, market.upper(), f"{market}{digits}"


# --------------------------------------------------------------------- 数据结构
@dataclass
class StockInfo:
    code: str
    market: str
    name: str = ""
    price: Optional[float] = None
    prev_close: Optional[float] = None
    open: Optional[float] = None
    high: Optional[float] = None
    low: Optional[float] = None
    pct_chg: Optional[float] = None
    chg: Optional[float] = None
    volume: Optional[float] = None
    amount: Optional[float] = None
    turnover: Optional[float] = None
    pe: Optional[float] = None
    pb: Optional[float] = None
    market_cap: Optional[float] = None
    float_cap: Optional[float] = None
    time: str = ""
    source: str = "tencent"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# 腾讯 qt 字段下标（v_[sym]="1~名称~代码~现价~昨收~今开~..."）
_IDX = {
    "name": 1,
    "code": 2,
    "price": 3,
    "prev_close": 4,
    "open": 5,
    "volume": 6,       # 手
    "time": 30,
    "chg": 31,
    "pct_chg": 32,
    "high": 33,
    "low": 34,
    "amount": 37,      # 万元
    "turnover": 38,
    "pe": 39,
    "pb": 46,
    "market_cap": 45,  # 亿元
    "float_cap": 44,   # 亿元
}


def _to_float(value: Any) -> Optional[float]:
    try:
        v = float(value)
        return v if v == v else None  # 排除 nan
    except (TypeError, ValueError):
        return None


def parse_qt_quote(text: str, digits: str, market: str) -> Optional[StockInfo]:
    """解析腾讯 ``v_sh600519="..."`` 格式的响应文本。"""
    parts = text.split('"')
    if len(parts) < 2:
        return None
    fields = parts[1].split("~")
    if len(fields) <= max(_IDX.values()):
        return None
    if fields[_IDX["code"]] and fields[_IDX["code"]] != digits:
        return None
    info = StockInfo(code=digits, market=market)
    for key, idx in _IDX.items():
        val = fields[idx]
        if key == "name" or key == "time":
            setattr(info, key, val.strip())
        elif key == "code":
            continue
        else:
            setattr(info, key, _to_float(val))
    return info


# --------------------------------------------------------------------- 网络获取
def fetch_quote(
    code: str,
    timeout: float = 8.0,
    retries: int = 2,
) -> StockInfo:
    """获取单只股票的实时信息快照；失败时抛出 ``StockInfoError``。"""
    digits, market, sym = normalize_code(code)
    url = _QT_URL.format(sym=sym)
    last_err: Optional[Exception] = None

    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": _UA, "Referer": "https://gu.qq.com/"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                text = resp.read().decode("gbk", errors="replace")
            info = parse_qt_quote(text, digits, market)
            if info is not None:
                return info
            raise StockInfoError(f"{sym} 返回内容无法解析：{text[:120]!r}")
        except StockInfoError:
            raise
        except (
            urllib.error.URLError,
            TimeoutError,
            OSError,
            ConnectionError,
            json.JSONDecodeError,
        ) as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(min(0.8 * attempt, 2.0))

    raise StockInfoError(f"获取 {sym} 行情失败：{type(last_err).__name__}: {last_err}")


def stock_info(code: str, timeout: float = 8.0, retries: int = 2) -> Dict[str, Any]:
    """获取股票信息，返回字典形式。"""
    return fetch_quote(code, timeout=timeout, retries=retries).to_dict()


def stock_name(code: str, timeout: float = 8.0, retries: int = 2) -> str:
    """只取股票名称；网络失败时返回空串。"""
    try:
        return fetch_quote(code, timeout=timeout, retries=retries).name
    except StockInfoError:
        return ""


# --------------------------------------------------------------------- CLI
if __name__ == "__main__":
    import argparse
    import sys

    p = argparse.ArgumentParser(description="查询 A 股基本信息与实时快照")
    p.add_argument("codes", nargs="+", help="股票代码，如 002466 / sh600519")
    p.add_argument("--json", action="store_true", help="以 JSON 输出")
    args = p.parse_args()

    results = []
    for c in args.codes:
        try:
            results.append(fetch_quote(c).to_dict())
        except StockInfoError as exc:
            print(f"[失败] {c}: {exc}", file=sys.stderr)

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for r in results:
            print(
                f"{r['market']}.{r['code']} {r['name']:<10} "
                f"现价 {r['price']} ({r['pct_chg']:+.2f}%)  "
                f"成交额 {r['amount']}万  换手 {r['turnover']}%"
            )
