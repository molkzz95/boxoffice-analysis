"""씨네21 박스오피스 Top10 정보와 전문가 20자평을 수집해 data/raw에 저장한다."""
import time
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

BASE_URL = 'https://www.cine21.com'
HEADERS = {'User-Agent': 'Mozilla/5.0'}
RAW_DIR = Path(__file__).resolve().parent.parent / 'data' / 'raw'


def get_soup(url):
    """주소의 HTML을 가져온다."""
    res = requests.get(url, headers=HEADERS, timeout=10)
    res.raise_for_status()
    return BeautifulSoup(res.text, 'html.parser')


def get_top10():
    """메인 페이지에서 박스오피스 Top10을 가져온다."""
    rows = []
    for movie in get_soup(BASE_URL).select('.swiper_movie_list .swiper-slide'):
        star_tag = movie.select_one('p.num')
        infos = movie.select('div.etc_info p')
        rows.append({
            'rank': movie.select_one('div.rank').get_text().strip(),
            'title': movie.select_one('p.title').get_text().strip(),
            'star': star_tag.get_text().strip() if star_tag else None,
            'movie_id': movie.select_one('a')['href'].split('=')[-1],
            'daily_audience': infos[0].get_text().strip(),   # 실제로는 최근 6일 합계
            'total_audience': infos[1].get_text().strip(),
            'open_date': infos[2].get_text().strip() if len(infos) > 2 else None,   # 개봉일이 없는 영화도 있음
        })
    return rows


def get_detail(movie_id):
    """상세 페이지에서 기본 정보와 전문가 20자평을 가져온다."""
    soup = get_soup(f'{BASE_URL}/movie/info/?movie_id={movie_id}')

    info = {}
    for li in soup.select('ul.info_list li'):
        texts = list(li.stripped_strings)
        info[texts[0]] = ', '.join(texts[1:])

    netizen_tag = soup.select_one('div.star_netizen p.num')
    detail = {
        'movie_id': movie_id,
        'genre': info.get('장르'),
        'grade': info.get('등급'),
        'runtime': info.get('시간'),
        'country': info.get('국가'),
        'director': info.get('감독'),
        'netizen_star': netizen_tag.get_text(strip=True) if netizen_tag else None,
    }

    reviews = []
    for rv in soup.select('ul.expert_star_list li'):
        reviews.append({
            'movie_id': movie_id,
            'critic': rv.select_one('p.name').get_text().strip(),
            'critic_star': rv.select_one('p.num').get_text().strip(),
            'review': rv.select_one('div.review').get_text().strip(),
        })
    return detail, reviews


def main():
    movie_path = RAW_DIR / 'cine21_movies.csv'
    review_path = RAW_DIR / 'cine21_reviews.csv'
    if movie_path.exists() or review_path.exists():
        print('이미 수집한 파일이 있어서 멈춥니다. 다시 받으려면 기존 파일을 옮기세요.')
        return

    top10 = get_top10()
    details, reviews = [], []
    for movie in top10:
        if not movie['movie_id'].isdigit():   # 상세 페이지가 없는 영화
            print(movie['title'], '상세 페이지 없음')
            continue
        detail, movie_reviews = get_detail(movie['movie_id'])
        details.append(detail)
        reviews.extend(movie_reviews)
        print(movie['title'], '완료')
        time.sleep(1)   # 서버에 부담을 주지 않도록 1초 간격

    df_movie = pd.merge(pd.DataFrame(top10), pd.DataFrame(details), on='movie_id', how='left')
    df_movie.to_csv(movie_path, index=False, encoding='utf-8-sig')
    pd.DataFrame(reviews).to_csv(review_path, index=False, encoding='utf-8-sig')
    print('영화', len(df_movie), '편 / 20자평', len(reviews), '개 저장')


if __name__ == '__main__':
    main()
