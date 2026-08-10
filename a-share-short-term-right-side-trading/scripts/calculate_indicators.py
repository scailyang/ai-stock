#!/usr/bin/env python3
"""
A股短线右侧量化交易策略 - 技术指标计算与信号评估工具

功能：
1. 从OHLCV数据计算核心技术指标（MACD/RSI/KDJ/MA/EMA/BOLL/OBV/ATR）
2. 根据信号矩阵评估买入/卖出/持有信号
3. 输出结构化决策建议

使用方式：
  python calculate_indicators.py --input <csv_file>
  python calculate_indicators.py --json <json_string>

输入数据格式（CSV或JSON）：
  需包含字段：date, open, high, low, close, volume, turnover（可选）

依赖：pandas, numpy
安装：pip install pandas numpy
"""

import argparse
import json
import sys
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd


# ============================================================================
# 一、技术指标计算函数
# ============================================================================

def calc_ma(close: pd.Series, periods: List[int] = [5, 10, 20, 60]) -> Dict[str, pd.Series]:
    """计算简单移动平均线"""
    result = {}
    for n in periods:
        result[f"MA{n}"] = close.rolling(window=n).mean()
    return result


def calc_ema(close: pd.Series, periods: List[int] = [5, 8, 12, 26]) -> Dict[str, pd.Series]:
    """计算指数移动平均线"""
    result = {}
    for n in periods:
        result[f"EMA{n}"] = close.ewm(span=n, adjust=False).mean()
    return result


def calc_macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> Dict[str, pd.Series]:
    """
    计算MACD指标
    返回：DIF（快线）、DEA（慢线）、MACD柱
    """
    ema_fast = close.ewm(span=fast, adjust=False).mean()
    ema_slow = close.ewm(span=slow, adjust=False).mean()
    dif = ema_fast - ema_slow
    dea = dif.ewm(span=signal, adjust=False).mean()
    macd_bar = (dif - dea) * 2
    return {"DIF": dif, "DEA": dea, "MACD_BAR": macd_bar}


def calc_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """计算RSI相对强弱指数"""
    delta = close.diff()
    gain = delta.where(delta > 0, 0)
    loss = -delta.where(delta < 0, 0)
    avg_gain = gain.ewm(com=period - 1, min_periods=period).mean()
    avg_loss = loss.ewm(com=period - 1, min_periods=period).mean()
    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    return rsi


def calc_kdj(high: pd.Series, low: pd.Series, close: pd.Series,
             n: int = 9, m1: int = 3, m2: int = 3) -> Dict[str, pd.Series]:
    """计算KDJ随机指标"""
    lowest_low = low.rolling(window=n).min()
    highest_high = high.rolling(window=n).max()
    rsv = (close - lowest_low) / (highest_high - lowest_low) * 100
    rsv = rsv.fillna(50)

    k = pd.Series(index=close.index, dtype=float)
    d = pd.Series(index=close.index, dtype=float)
    k.iloc[0] = 50
    d.iloc[0] = 50
    for i in range(1, len(close)):
        k.iloc[i] = (m1 - 1) / m1 * k.iloc[i - 1] + 1 / m1 * rsv.iloc[i]
        d.iloc[i] = (m2 - 1) / m2 * d.iloc[i - 1] + 1 / m2 * k.iloc[i]
    j = 3 * k - 2 * d
    return {"K": k, "D": d, "J": j}


def calc_boll(close: pd.Series, n: int = 20, k: float = 2.0) -> Dict[str, pd.Series]:
    """计算布林带"""
    mid = close.rolling(window=n).mean()
    std = close.rolling(window=n).std()
    upper = mid + k * std
    lower = mid - k * std
    return {"BOLL_UPPER": upper, "BOLL_MID": mid, "BOLL_LOWER": lower}


def calc_obv(close: pd.Series, volume: pd.Series) -> pd.Series:
    """计算OBV能量潮"""
    direction = np.sign(close.diff())
    direction.iloc[0] = 0
    obv = (direction * volume).cumsum()
    return obv


def calc_atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    """计算ATR真实波幅"""
    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.rolling(window=period).mean()
    return atr


def calc_volume_ratio(volume: pd.Series, n: int = 5) -> pd.Series:
    """计算量比"""
    avg_vol = volume.rolling(window=n).mean()
    return volume / avg_vol


def calc_turnover_rate(volume: pd.Series, shares: float) -> pd.Series:
    """计算换手率（需要流通股本）"""
    return volume / shares * 100


# ============================================================================
# 二、信号检测函数
# ============================================================================

def detect_golden_cross(fast: pd.Series, slow: pd.Series) -> bool:
    """检测金叉：今日快线>慢线 且 昨日快线<=慢线"""
    if len(fast) < 2 or len(slow) < 2:
        return False
    return fast.iloc[-1] > slow.iloc[-1] and fast.iloc[-2] <= slow.iloc[-2]


def detect_death_cross(fast: pd.Series, slow: pd.Series) -> bool:
    """检测死叉：今日快线<慢线 且 昨日快线>=慢线"""
    if len(fast) < 2 or len(slow) < 2:
        return False
    return fast.iloc[-1] < slow.iloc[-1] and fast.iloc[-2] >= slow.iloc[-2]


def detect_top_divergence(close: pd.Series, indicator: pd.Series,
                          lookback: int = 20) -> bool:
    """检测顶背离：价格创新高但指标未创新高"""
    if len(close) < lookback or len(indicator) < lookback:
        return False
    recent_close = close.iloc[-lookback:]
    recent_ind = indicator.iloc[-lookback:]
    price_new_high = recent_close.iloc[-1] >= recent_close.max() * 0.98
    ind_not_new_high = recent_ind.iloc[-1] < recent_ind.max() * 0.95
    return price_new_high and ind_not_new_high


def detect_volume_anomaly(close: pd.Series, volume: pd.Series, n: int = 5) -> Optional[str]:
    """检测量价异常"""
    if len(volume) < n + 1:
        return None
    avg_vol = volume.iloc[-n-1:-1].mean()
    current_vol = volume.iloc[-1]
    vol_ratio = current_vol / avg_vol if avg_vol > 0 else 1

    price_change = (close.iloc[-1] - close.iloc[-2]) / close.iloc[-2] * 100

    if vol_ratio > 2.0 and abs(price_change) < 1.0:
        return "放量滞涨"
    if vol_ratio > 2.0 and price_change < -2.0:
        return "放量大跌"
    if vol_ratio < 0.5:
        return "异常缩量"
    return None


# ============================================================================
# 三、信号矩阵评估
# ============================================================================

def evaluate_buy_signals(df: pd.DataFrame, indicators: Dict) -> Tuple[int, List[str]]:
    """
    评估买入信号矩阵
    返回：(信号计数, 信号详情列表)
    """
    signals = []
    close = df["close"]

    # 1. 均线多头排列
    ma = indicators.get("ma", {})
    if all(k in ma for k in ["MA5", "MA10", "MA20"]):
        if (ma["MA5"].iloc[-1] > ma["MA10"].iloc[-1] > ma["MA20"].iloc[-1]
                and close.iloc[-1] > ma["MA5"].iloc[-1]):
            signals.append("均线多头排列（MA5>MA10>MA20，收盘价站上MA5）")

    # 2. MACD金叉或红柱放大
    macd = indicators.get("macd", {})
    if macd:
        if detect_golden_cross(macd["DIF"], macd["DEA"]):
            signals.append("MACD金叉（DIF上穿DEA）")
        elif macd["MACD_BAR"].iloc[-1] > 0 and macd["MACD_BAR"].iloc[-1] > macd["MACD_BAR"].iloc[-2]:
            signals.append("MACD红柱放大")

    # 3. RSI在50-70区间
    rsi = indicators.get("rsi")
    if rsi is not None and len(rsi) > 0:
        rsi_val = rsi.iloc[-1]
        if 50 <= rsi_val <= 70:
            signals.append(f"RSI强势区（RSI={rsi_val:.1f}）")

    # 4. KDJ金叉
    kdj = indicators.get("kdj", {})
    if kdj:
        if detect_golden_cross(kdj["K"], kdj["D"]) and kdj["J"].iloc[-1] < 100:
            signals.append("KDJ金叉（K上穿D，J<100）")

    # 5. 量能放大
    vol_ratio = indicators.get("volume_ratio")
    if vol_ratio is not None and len(vol_ratio) > 0:
        vr = vol_ratio.iloc[-1]
        if vr > 1.5:
            signals.append(f"量能放大（量比={vr:.2f}）")

    # 6. K线形态：阳线且今日收盘>昨日收盘
    if len(close) >= 2:
        if close.iloc[-1] > close.iloc[-2] and df["close"].iloc[-1] > df["open"].iloc[-1]:
            # 检查阳包阴
            if (df["close"].iloc[-2] < df["open"].iloc[-2]  # 昨日阴线
                    and df["close"].iloc[-1] > df["open"].iloc[-2]  # 今日收盘>昨日开盘
                    and df["open"].iloc[-1] < df["close"].iloc[-2]):  # 今日开盘<昨日收盘
                signals.append("阳包阴形态")
            else:
                signals.append("放量阳线")

    # 7. 突破20日高点
    if len(close) >= 21:
        high_20 = df["high"].iloc[-21:-1].max()
        if close.iloc[-1] > high_20:
            signals.append("突破20日高点")

    return len(signals), signals


def evaluate_sell_signals(df: pd.DataFrame, indicators: Dict,
                          buy_price: Optional[float] = None) -> Tuple[int, List[str]]:
    """
    评估卖出信号矩阵
    返回：(信号计数, 信号详情列表)
    """
    signals = []
    close = df["close"]

    # 1. MACD死叉或绿柱放大
    macd = indicators.get("macd", {})
    if macd:
        if detect_death_cross(macd["DIF"], macd["DEA"]):
            signals.append("MACD死叉（DIF下穿DEA）")
        elif macd["MACD_BAR"].iloc[-1] < 0 and macd["MACD_BAR"].iloc[-1] < macd["MACD_BAR"].iloc[-2]:
            signals.append("MACD绿柱放大")

    # 2. RSI严重超买
    rsi = indicators.get("rsi")
    if rsi is not None and len(rsi) > 0:
        rsi_val = rsi.iloc[-1]
        if rsi_val > 80:
            signals.append(f"RSI严重超买（RSI={rsi_val:.1f}）")

    # 3. 顶背离
    if rsi is not None and len(rsi) > 20:
        if detect_top_divergence(close, rsi):
            signals.append("RSI顶背离")
    if macd and len(macd["DIF"]) > 20:
        if detect_top_divergence(close, macd["DIF"]):
            signals.append("MACD顶背离")

    # 4. 放量滞涨
    vol_anomaly = detect_volume_anomaly(close, df["volume"])
    if vol_anomaly:
        signals.append(f"量价异常：{vol_anomaly}")

    # 5. 跌破5日均线
    ma = indicators.get("ma", {})
    if "MA5" in ma and len(ma["MA5"]) > 0:
        if close.iloc[-1] < ma["MA5"].iloc[-1]:
            signals.append("跌破5日均线")

    # 6. KDJ高位死叉
    kdj = indicators.get("kdj", {})
    if kdj:
        if detect_death_cross(kdj["K"], kdj["D"]) and kdj["K"].iloc[-1] > 80:
            signals.append("KDJ高位死叉（K>80）")

    # 7. 硬止损
    if buy_price is not None and len(close) > 0:
        loss_pct = (close.iloc[-1] - buy_price) / buy_price * 100
        if loss_pct <= -8:
            signals.append(f"硬止损触发（亏损{loss_pct:.1f}%）")
        elif loss_pct <= -5:
            signals.append(f"接近硬止损（亏损{loss_pct:.1f}%）")

    return len(signals), signals


def generate_decision(buy_count: int, sell_count: int,
                      buy_signals: List[str], sell_signals: List[str]) -> Dict:
    """生成交易决策"""
    if sell_count >= 4:
        action = "强卖出"
        action_detail = "立即全部清仓"
    elif sell_count >= 2:
        action = "卖出"
        action_detail = "分批减仓或清仓"
    elif buy_count >= 5 and sell_count == 0:
        action = "强买入"
        action_detail = "满仓试探 + 随后加仓"
    elif buy_count >= 3 and sell_count <= 1:
        action = "买入"
        action_detail = "试探仓 30%-50%"
    elif sell_count <= 1 and buy_count <= 2:
        action = "持有"
        action_detail = "继续持有，观察信号变化"
    else:
        action = "持有"
        action_detail = "信号中性，默认偏向持有"

    return {
        "action": action,
        "action_detail": action_detail,
        "buy_signal_count": buy_count,
        "sell_signal_count": sell_count,
        "buy_signals": buy_signals,
        "sell_signals": sell_signals,
    }


# ============================================================================
# 四、主流程
# ============================================================================

def load_data(input_path: str = None, json_str: str = None) -> pd.DataFrame:
    """加载OHLCV数据"""
    if json_str:
        data = json.loads(json_str)
        df = pd.DataFrame(data)
    elif input_path:
        df = pd.read_csv(input_path)
    else:
        raise ValueError("需要提供 --input 或 --json 参数")

    # 确保列名统一
    col_map = {
        "date": "date", "time": "date", "datetime": "date",
        "open": "open", "开盘": "open",
        "high": "high", "最高": "high",
        "low": "low", "最低": "low",
        "close": "close", "收盘": "close",
        "volume": "volume", "成交量": "volume", "vol": "volume",
    }
    df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})

    required = ["open", "high", "low", "close", "volume"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"数据缺少必要列：{missing}")

    df = df.sort_values("date").reset_index(drop=True)
    return df


def analyze(df: pd.DataFrame, buy_price: Optional[float] = None) -> Dict:
    """完整分析流程"""
    close = df["close"]
    high = df["high"]
    low = df["low"]
    volume = df["volume"]

    # 计算所有指标
    indicators = {
        "ma": calc_ma(close),
        "ema": calc_ema(close),
        "macd": calc_macd(close),
        "rsi": calc_rsi(close),
        "kdj": calc_kdj(high, low, close),
        "boll": calc_boll(close),
        "obv": calc_obv(close, volume),
        "atr": calc_atr(high, low, close),
        "volume_ratio": calc_volume_ratio(volume),
    }

    # 获取最新数据
    latest = df.iloc[-1]
    ma = indicators["ma"]
    macd = indicators["macd"]
    rsi = indicators["rsi"]
    kdj = indicators["kdj"]
    atr = indicators["atr"]
    vol_ratio = indicators["volume_ratio"]

    # 评估信号
    buy_count, buy_signals = evaluate_buy_signals(df, indicators)
    sell_count, sell_signals = evaluate_sell_signals(df, indicators, buy_price)
    decision = generate_decision(buy_count, sell_count, buy_signals, sell_signals)

    # 构建结果
    result = {
        "stock_info": {
            "date": str(latest.get("date", "")),
            "close": round(latest["close"], 2),
            "change_pct": round((close.iloc[-1] - close.iloc[-2]) / close.iloc[-2] * 100, 2)
            if len(close) > 1 else 0,
            "volume": int(latest["volume"]),
        },
        "indicators": {
            "MA5": round(ma["MA5"].iloc[-1], 2) if not ma["MA5"].isna().iloc[-1] else None,
            "MA10": round(ma["MA10"].iloc[-1], 2) if not ma["MA10"].isna().iloc[-1] else None,
            "MA20": round(ma["MA20"].iloc[-1], 2) if not ma["MA20"].isna().iloc[-1] else None,
            "MA60": round(ma["MA60"].iloc[-1], 2) if not ma["MA60"].isna().iloc[-1] else None,
            "DIF": round(macd["DIF"].iloc[-1], 4),
            "DEA": round(macd["DEA"].iloc[-1], 4),
            "MACD_BAR": round(macd["MACD_BAR"].iloc[-1], 4),
            "RSI": round(rsi.iloc[-1], 2) if not rsi.isna().iloc[-1] else None,
            "K": round(kdj["K"].iloc[-1], 2),
            "D": round(kdj["D"].iloc[-1], 2),
            "J": round(kdj["J"].iloc[-1], 2),
            "ATR": round(atr.iloc[-1], 4) if not atr.isna().iloc[-1] else None,
            "volume_ratio": round(vol_ratio.iloc[-1], 2) if not vol_ratio.isna().iloc[-1] else None,
        },
        "signals": {
            "buy_count": buy_count,
            "sell_count": sell_count,
            "buy_signals": buy_signals,
            "sell_signals": sell_signals,
        },
        "decision": decision,
    }

    if buy_price:
        result["position"] = {
            "buy_price": buy_price,
            "current_price": round(latest["close"], 2),
            "profit_pct": round((latest["close"] - buy_price) / buy_price * 100, 2),
        }

    return result


def format_output(result: Dict) -> str:
    """格式化输出"""
    lines = []
    lines.append("=" * 60)
    lines.append("A股短线右侧量化交易策略 - 技术分析报告")
    lines.append("=" * 60)

    si = result["stock_info"]
    lines.append(f"\n【行情信息】")
    lines.append(f"  日期：{si['date']}")
    lines.append(f"  收盘价：{si['close']}")
    lines.append(f"  涨跌幅：{si['change_pct']}%")
    lines.append(f"  成交量：{si['volume']:,}")

    ind = result["indicators"]
    lines.append(f"\n【技术指标】")
    lines.append(f"  MA5={ind['MA5']}  MA10={ind['MA10']}  MA20={ind['MA20']}  MA60={ind['MA60']}")
    lines.append(f"  MACD: DIF={ind['DIF']}  DEA={ind['DEA']}  BAR={ind['MACD_BAR']}")
    lines.append(f"  RSI={ind['RSI']}  K={ind['K']}  D={ind['D']}  J={ind['J']}")
    lines.append(f"  ATR={ind['ATR']}  量比={ind['volume_ratio']}")

    sig = result["signals"]
    lines.append(f"\n【信号评估】")
    lines.append(f"  买入信号：{sig['buy_count']} 项")
    for s in sig["buy_signals"]:
        lines.append(f"    ✓ {s}")
    lines.append(f"  卖出信号：{sig['sell_count']} 项")
    for s in sig["sell_signals"]:
        lines.append(f"    ✗ {s}")

    if "position" in result:
        pos = result["position"]
        lines.append(f"\n【持仓信息】")
        lines.append(f"  买入价：{pos['buy_price']}")
        lines.append(f"  当前价：{pos['current_price']}")
        lines.append(f"  盈亏：{pos['profit_pct']}%")

    dec = result["decision"]
    lines.append(f"\n【交易决策】")
    lines.append(f"  操作：{dec['action']}")
    lines.append(f"  说明：{dec['action_detail']}")
    lines.append("=" * 60)

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="A股短线右侧量化交易 - 技术指标计算与信号评估")
    parser.add_argument("--input", "-i", help="CSV文件路径")
    parser.add_argument("--json", "-j", help="JSON格式OHLCV数据字符串")
    parser.add_argument("--buy-price", "-b", type=float, help="买入价格（用于止损评估）")
    parser.add_argument("--output", "-o", choices=["text", "json"], default="text",
                        help="输出格式：text（默认）或 json")
    args = parser.parse_args()

    try:
        df = load_data(input_path=args.input, json_str=args.json)
        result = analyze(df, buy_price=args.buy_price)

        if args.output == "json":
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(format_output(result))
    except Exception as e:
        print(f"错误：{e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
