"""Indicators (auxiliary only; structure is authoritative)."""
def ema_series(values, span):
    if not values: return []
    k = 2/(span+1); out=[values[0]]
    for v in values[1:]: out.append(v*k+out[-1]*(1-k))
    return out

def macd(closes, fast=12, slow=26, signal=9):
    if len(closes) < slow: 
        return [0.0]*len(closes), [0.0]*len(closes), [0.0]*len(closes)
    ef, es = ema_series(closes, fast), ema_series(closes, slow)
    dif = [a-b for a,b in zip(ef,es)]
    dea = ema_series(dif, signal)
    hist = [2*(d-e) for d,e in zip(dif,dea)]
    return dif, dea, hist

def hist_area(hist, start, end, direction):
    """Sum same-sign histogram between bar indices (clamped)."""
    s = max(0,start); e = min(len(hist)-1,end)
    if direction=="up": return sum(max(0.0,hist[i]) for i in range(s,e+1))
    return sum(max(0.0,-hist[i]) for i in range(s,e+1))
