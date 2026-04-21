import os
from datetime import datetime
from urllib.parse import urlencode

import requests
import xmltodict


BASE_URL = "http://plus.kipris.or.kr"

# 출원번호 단건 조회
_BIBLIO_PATH = "/kipo-api/kipi/patUtiModInfoSearchSevice/getBibliographySumryInfoSearch"
# 키워드/출원인/발명자 등 다건 검색
_ADVANCED_PATH = "/kipo-api/kipi/patUtiModInfoSearchSevice/getAdvancedSearch"

SERVICE_PATHS = {
       "1": _BIBLIO_PATH,
       "2": _BIBLIO_PATH,
}


def normalize_item(items):
       """API 응답 item이 dict/list 모두 가능하므로 리스트로 정규화한다."""
       if items is None:
              return []
       if isinstance(items, list):
              return items
       return [items]


def _build_detail_params(keyword="", applicant="", inventor="", years=""):
       """상세검색용 파라미터를 구성한다. 비어있는 값은 제외한다."""
       params = {}

       if keyword:
              params["inventionTitle"] = keyword
       if applicant:
              params["applicantName"] = applicant
       if inventor:
              params["inventorName"] = inventor

       if years:
              try:
                     years_int = int(years)
                     if 1 <= years_int <= 10:
                            this_year = datetime.now().year
                            from_year = this_year - years_int
                            params["applicationDateFrom"] = f"{from_year}0101"
                            params["applicationDateTo"] = f"{this_year}1231"
              except ValueError:
                     pass

       return params


def call_kipris_bibliography(
       service_key,
       application_number,
       search_type,
       keyword="",
       applicant="",
       inventor="",
       years="",
       num_of_rows=10,
       page_no=1,
):
       # 키워드/출원인/발명자 중 하나라도 있으면 상세검색 엔드포인트 사용
       use_advanced = any([keyword, applicant, inventor])
       if use_advanced:
              service_path = _ADVANCED_PATH
       else:
              service_path = SERVICE_PATHS[search_type]

       url = BASE_URL + service_path
       params = {
              "ServiceKey": service_key,
              "numOfRows": str(num_of_rows),
              "pageNo": str(page_no),
       }
       if application_number:
              params["applicationNumber"] = application_number
       params.update(_build_detail_params(keyword, applicant, inventor, years))

       response = requests.get(url, params=params, timeout=20)
       response.raise_for_status()
       data = xmltodict.parse(response.content)

       response_data = data.get("response") or {}
       header = response_data.get("header") or {}
       body = response_data.get("body") or {}
       result_code = str(header.get("resultCode", ""))
       result_msg = header.get("resultMsg", "")

       if result_code and result_code not in {"00", "0"}:
              raise ValueError(f"API 오류: [{result_code}] {result_msg}")

       items = body.get("items") or {}
       item = items.get("item") if isinstance(items, dict) else None

       # getAdvancedSearch 는 count가 response 최상위에 위치
       count_data = response_data.get("count") or body.get("count") or {}
       if isinstance(count_data, dict):
              total = count_data.get("totalCount", "0")
       else:
              total = str(count_data)

       return {
              "header": header,
              "count": total,
              "items": normalize_item(item),
              "raw": data,
              "request_url": f"{url}?{urlencode(params)}",
              "use_advanced": use_advanced,
       }


def print_search_result(result):
       print("\n## API 호출 결과 ##")
       print(f"호출 URL: {result['request_url']}")
       print(f"조회 건수(count): {result['count']}")

       items = result["items"]
       if not items:
              print("조회 결과가 없습니다.")
              return

       print("\n## 검색 결과 상세 ##")
       for idx, row in enumerate(items, start=1):
              print(f"\n[{idx}] ------------------------------")
              for key, value in row.items():
                     text = "" if value is None else str(value)
                     print(f"{key}\t:\t{text}")


def prompt_search_type():
       print("\n검색 구분을 선택하세요.")
       print("1. 특허")
       print("2. 실용신안")
       while True:
              selected = input("선택(1/2): ").strip()
              if selected in SERVICE_PATHS:
                     return selected
              print("잘못된 입력입니다. 1 또는 2를 입력하세요.")


def main():
       print("KIPRIS Plus 특허/실용신안 검색 프로그램")
       print("종료하려면 출원번호 입력 시 q를 입력하세요.")

       service_key = os.getenv("KIPRIS_SERVICE_KEY", "").strip()
       if not service_key:
              service_key = input("KIPRIS ServiceKey를 입력하세요: ").strip()

       if not service_key:
              print("ServiceKey가 필요합니다. 프로그램을 종료합니다.")
              return

       while True:
              search_type = prompt_search_type()
              application_number = input("출원번호를 입력하세요: ").strip()

              if application_number.lower() == "q":
                     print("프로그램을 종료합니다.")
                     break

              if not application_number:
                     print("출원번호를 입력하세요.")
                     continue

              try:
                     result = call_kipris_bibliography(
                            service_key=service_key,
                            application_number=application_number,
                            search_type=search_type,
                     )
                     print_search_result(result)
              except requests.RequestException as exc:
                     print(f"네트워크/HTTP 오류가 발생했습니다: {exc}")
              except ValueError as exc:
                     print(str(exc))
              except Exception as exc:  # 예상치 못한 응답 형식 보호
                     print(f"처리 중 오류가 발생했습니다: {exc}")


if __name__ == "__main__":
       main()




