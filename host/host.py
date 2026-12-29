"""크롬 확장프로그램과 카카오톡을 잇는 native messaging 호스트. 크롬이 직접 실행한다."""
import json
import struct
import sys

import kakao


def handle(msg):
    room = kakao.room(msg["room"])
    if msg["cmd"] == "send":
        kakao.send(room, msg["text"])
        return {}
    count = msg.get("count", 10)
    return {"messages": kakao.history(room, count)[-count:]}


def main():
    stdin, stdout = sys.stdin.buffer, sys.stdout.buffer
    try:
        while len(size := stdin.read(4)) == 4:
            msg = json.loads(stdin.read(struct.unpack("=I", size)[0]))
            try:
                with kakao.lock():
                    reply = handle(msg)
            except RuntimeError as e:
                reply = {"error": str(e), "wrongRoom": isinstance(e, kakao.WrongRoom)}
            except Exception as e:  # 요청 하나가 실패해도 연결은 유지한다
                reply = {"error": f"예상하지 못한 오류예요 ({type(e).__name__}: {e})"}
            data = json.dumps({"id": msg["id"], **reply}).encode()
            stdout.write(struct.pack("=I", len(data)) + data)
            stdout.flush()
    finally:
        kakao.close_hidden()


if __name__ == "__main__":
    main()
