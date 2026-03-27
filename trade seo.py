import ccxt
import pandas as pd
import time
from datetime import datetime
import requests # 텔레그램 알림을 위한 라이브러리

# --- 설정 ---
# 거래소 API 설정 (실제 값으로 변경 필수!)
BITGET_API_KEY = "YOUR_BITGET_API_KEY"
BITGET_API_SECRET = "YOUR_BITGET_API_SECRET"

# 텔레그램 설정
TELEGRAM_TOKEN = "YOUR_TELEGRAM_BOT_TOKEN"
TELEGRAM_CHAT_ID = "YOUR_TELEGRAM_CHAT_ID"

LARGE_CANDLE_MULTIPLIER = 1.5
AVG_BODY_PERIOD = 20
SYMBOL = 'BTC/USDT'
ORDER_AMOUNT_USDT = 100 # 주문할 금액 (예: 100 USDT)

class Trendline:
    def __init__(self, p1_str, p2_str):
        try:
            time_str1, price1 = p1_str.split(',')
            time_str2, price2 = p2_str.split(',')
            self.p1_time = datetime.strptime(time_str1.strip(), "%Y-%m-%d %H:%M:%S")
            self.p1_price = float(price1.strip())
            self.p2_time = datetime.strptime(time_str2.strip(), "%Y-%m-%d %H:%M:%S")
            self.p2_price = float(price2.strip())
            x1, y1 = self.p1_time.timestamp(), self.p1_price
            x2, y2 = self.p2_time.timestamp(), self.p2_price
            self.slope = (y2 - y1) / (x2 - x1)
            self.intercept = y1 - self.slope * x1
            print("\n✅ 추세선 정보 설정 완료.")
        except Exception as e:
            print(f"❌ 오류: 입력 형식이 잘못되었습니다. (예: 2025-09-18 11:00:00, 112646)")
            raise e

    def get_price_at_time(self, target_time):
        target_timestamp = pd.Timestamp(target_time).timestamp()
        return self.slope * target_timestamp + self.intercept

# ccxt 거래소 인스턴스 생성
# 데이터 수집용 거래소 (수수료 저렴한 바이낸스 등 사용 가능)
data_exchange = ccxt.binance({ 'options': { 'defaultType': 'future' }})
# 실제 주문용 거래소
order_exchange = ccxt.bitget({
    'apiKey': BITGET_API_KEY,
    'secret': BITGET_API_SECRET,
    'options': {
        'defaultType': 'swap', # 선물 거래
    },
})
order_exchange.load_markets()


def get_ohlcv_data(symbol, timeframe, limit=100):
    try:
        ohlcv = data_exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
        df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
        return df.set_index('timestamp')
    except Exception as e:
        print(f"API 데이터 요청 오류: {e}")
        return None

def send_telegram_message(message):
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        params = {"chat_id": TELEGRAM_CHAT_ID, "text": message}
        requests.get(url, params=params)
        print(f"\n📢 텔레그램 알림 전송 완료!")
    except Exception as e:
        print(f"\n❌ 텔레그램 알림 전송 실패: {e}")

def place_order(symbol, side, leverage, sl_price, tp_price):
    try:
        # 레버리지 설정
        order_exchange.set_leverage(leverage, symbol)
        
        # 시장가 주문 수량 계산
        ticker = order_exchange.fetch_ticker(symbol)
        price = ticker['last']
        amount = ORDER_AMOUNT_USDT / price

        # 시장가 주문 실행
        order = order_exchange.create_market_order(symbol, side, amount)
        print(f"\n✅✅✅ [{side.upper()}] 주문 실행 완료! ✅✅✅")
        
        message = (f"--- 🔥 자동 주문 실행 🔥 ---\n"
                   f"종목: {symbol}\n"
                   f"포지션: {side.upper()}\n"
                   f"수량: {amount:.4f} BTC\n"
                   f"진입 가격: ${price:.2f}\n"
                   f"레버리지: {leverage}x\n"
                   f"손절가: ${sl_price:.2f}\n"
                   f"익절가: ${tp_price:.2f}")
        print(message)
        send_telegram_message(message)
        return True

    except Exception as e:
        error_message = f"❌ 자동 주문 실행 실패: {e}"
        print(error_message)
        send_telegram_message(error_message)
        return False

def get_user_setup():
    print("--- 📈 리테스트 자동 진입 시스템 초기 설정을 시작합니다 📉 ---")
    print("⚠️ 전제: 의미있는 '돌파/붕괴'는 이미 발생했음을 가정합니다.")
    
    timeframe = input("1. 사용할 타임프레임 (예: '1h'): ").strip()
    trend_type = input("2. 추세선 타입 ('상승' 또는 '하락'): ").strip()
    if trend_type not in ['상승', '하락']:
        print("❌ '상승' 또는 '하락'만 입력 가능합니다.")
        return [None]*8
    
    p1_str = input(f"3. (과거) 첫 번째 꼭짓점 정보: ")
    p2_str = input(f"4. (과거) 두 번째 꼭짓점 정보: ")
    trendline = Trendline(p1_str, p2_str)
    
    stop_loss = float(input("5. 손절(Stop Loss) 가격: "))
    take_profit = float(input("6. 익절(Take Profit) 가격: "))
    leverage = int(input("7. 레버리지(배율): "))
    buffer_percentage = float(input("8. 진입 허용 범위(버퍼) % (예: 0.2): ").strip())
    buffer = buffer_percentage / 100.0

    print("\n✅ 설정 완료. 지금부터 리테스트 자동 진입 감시를 시작합니다.")
    print("-" * 50)
    send_telegram_message(f"📈 [{SYMBOL} {timeframe}] 리테스트 자동 진입 시스템 가동. '{trend_type}' 추세선 감시를 시작합니다.")
    return timeframe, trendline, trend_type, stop_loss, take_profit, leverage, buffer, buffer_percentage

def main():
    setup_params = get_user_setup()
    if not setup_params[0]: return
    timeframe, trendline, trend_type, sl_price, tp_price, leverage, buffer, buffer_percentage = setup_params

    # '돌파' 감시 상태 없이 바로 '리테스트' 감시 시작
    while True:
        try:
            df = get_ohlcv_data(SYMBOL, timeframe)
            if df is None:
                time.sleep(20)
                continue
            
            last_closed_candle = df.iloc[-2]
            trendline_price = trendline.get_price_at_time(last_closed_candle.name)
            
            entry_trigger_price = 0 # 초기화
            
            if trend_type == '상승': # 숏 포지션 진입 (리테스트)
                entry_trigger_price = trendline_price * (1 - buffer)
                if last_closed_candle['high'] >= entry_trigger_price:
                    message = (f"🚨 숏(매도) 리테스트 조건 충족! 자동 주문을 시도합니다.\n"
                               f" - 조건: 고가(${last_closed_candle['high']:.2f}) >= 버퍼 적용가(${entry_trigger_price:.2f})\n"
                               f" - 추세선 원가: ${trendline_price:.2f} (버퍼: {buffer_percentage}%)")
                    print("\n" + message)
                    send_telegram_message(message)
                    if place_order(SYMBOL, 'sell', leverage, sl_price, tp_price):
                        break
            
            elif trend_type == '하락': # 롱 포지션 진입 (리테스트)
                entry_trigger_price = trendline_price * (1 + buffer)
                if last_closed_candle['low'] <= entry_trigger_price:
                    message = (f"🚨 롱(매수) 리테스트 조건 충족! 자동 주문을 시도합니다.\n"
                               f" - 조건: 저가(${last_closed_candle['low']:.2f}) <= 버퍼 적용가(${entry_trigger_price:.2f})\n"
                               f" - 추세선 원가: ${trendline_price:.2f} (버퍼: {buffer_percentage}%)")
                    print("\n" + message)
                    send_telegram_message(message)
                    if place_order(SYMBOL, 'buy', leverage, sl_price, tp_price):
                        break

            # 현재 상태를 보기 쉽게 출력
            current_time_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            target_price_info = f"타겟 존: ${entry_trigger_price:.2f}"
            print(f"[{current_time_str}] 리테스트 감시 중... 현재가: ${last_closed_candle['close']:.2f}, {target_price_info}")
            
            time.sleep(30)
        except Exception as e:
            error_message = f"메인 루프 오류 발생: {e}"
            print(error_message)
            send_telegram_message(f"🚨 시스템 오류 발생: {e}")
            time.sleep(30)

if __name__ == "__main__":
    main()
