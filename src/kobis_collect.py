"""KOBIS 일별 박스오피스 Top10을 수집해 data/raw에 저장한다."""
import os
import time
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

# 수집할 기간과 파일 이름 (하루 호출 한도가 3,000회라 두 기간을 다른 날에 나눠 수집)
START, END, FILE_NAME = '2023-12-03', '2026-12-01', 'kobis_daily_3y.csv'
# START, END, FILE_NAME = '2017-01-01', '2023-12-02', 'kobis_daily_2017_2023.csv'

API_URL = 'http://www.kobis.or.kr/kobisopenapi/webservice/rest/boxoffice/searchDailyBoxOfficeList.json'
ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / 'data' / 'raw'


def get_daily(api_key, target_dt):
    """하루치 Top10을 가져온다."""
    res = requests.get(API_URL, params={'key': api_key, 'targetDt': target_dt}, timeout=30)
    movies = res.json()['boxOfficeResult']['dailyBoxOfficeList']
    for movie in movies:
        movie['targetDt'] = target_dt   # 어느 날짜의 순위인지 붙이기
    return movies


def collect(api_key, dates):
    """여러 날짜를 수집하고, 실패한 날짜는 따로 모은다."""
    rows, failed = [], []
    for target_dt in dates:
        try:
            rows.extend(get_daily(api_key, target_dt))
        except Exception as e:
            # 에러 내용에는 인증키가 든 주소가 나올 수 있어서 종류만 출력
            print(target_dt, '실패:', type(e).__name__)
            failed.append(target_dt)
        time.sleep(0.5)
    return rows, failed


def main():
    load_dotenv(ROOT / '.env')
    api_key = os.getenv('KOBIS_API_KEY')
    if not api_key:
        print('.env 파일에 KOBIS_API_KEY를 넣어 주세요.')
        return

    path = RAW_DIR / FILE_NAME
    if path.exists():
        print(FILE_NAME, '파일이 이미 있어서 멈춥니다. 다시 받으려면 기존 파일을 옮기세요.')
        return

    dates = pd.date_range(START, END).strftime('%Y%m%d')[::-1]   # 최근 날짜부터
    rows, failed = collect(api_key, dates)
    if failed:   # 실패한 날짜는 한 번 더 시도
        retry_rows, failed = collect(api_key, failed)
        rows.extend(retry_rows)

    if not rows:
        print('수집된 데이터가 없습니다. 인증키를 확인하세요.')
        return

    pd.DataFrame(rows).to_csv(path, index=False, encoding='utf-8-sig')
    print(len(rows), '건 저장 /', '실패한 날짜:', failed)


if __name__ == '__main__':
    main()
