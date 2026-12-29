"""크롬 확장프로그램과 카카오톡을 잇는 native messaging 호스트. 크롬이 직접 실행한다."""
import json
import struct
import sys

import kakao


PAGE = 10


def page(messages, skip):
    """최신 메시지 skip개를 건너뛴 다음 10개 (오래된 것부터)"""
    end = max(0, len(messages) - skip)
    return messages[max(0, end - PAGE):end]


def handle(msg):
    room = kakao.room(msg["room"])
    if msg["cmd"] == "send":
        kakao.send(room, msg["text"])
        return {}
    return {"messages": page(kakao.history(room, msg["skip"] + PAGE), msg["skip"])}


def main():
    stdin, stdout = sys.stdin.buffer, sys.stdout.buffer
    try:
        while len(size := stdin.read(4)) == 4:
            msg = json.loads(stdin.read(struct.unpack("=I", size)[0]))
            try:
                with kakao.lock():
                    reply = handle(msg)
            except (RuntimeError, OSError) as e:
                reply = {"error": str(e), "wrongRoom": isinstance(e, kakao.WrongRoom)}
            data = json.dumps({"id": msg["id"], **reply}).encode()
            stdout.write(struct.pack("=I", len(data)) + data)
            stdout.flush()
    finally:
        kakao.close_hidden()


if __name__ == "__main__":
    main()
