"""python test_kakao.py  (카카오톡 없이 실행됨)"""
from host import page
from kakao import parse

got = parse(
    "2026년 12월 28일 월요일\r\n"
    "[철수] [오후 11:59] 첫 줄\r\n둘째 줄\r\n\r\n"
    "2026년 12월 29일 화요일\r\n"
    "[우리 [팀]] [오전 9:05] [공지] 회의 10:30\r\n"
    "[Kim] [9:06 AM] hi\r\n"
)
assert got == [
    {"who": "철수", "time": "오후 11:59", "text": "첫 줄\n둘째 줄"},
    {"who": "우리 [팀]", "time": "오전 9:05", "text": "[공지] 회의 10:30"},
    {"who": "Kim", "time": "9:06 AM", "text": "hi"},
], got
assert parse("") == []

nums = list(range(1, 26))  # 25가 최신
assert page(nums, 0) == list(range(16, 26))
assert page(nums, 10) == list(range(6, 16))
assert page(nums, 20) == [1, 2, 3, 4, 5]
assert page(nums, 30) == []
print("ok")
