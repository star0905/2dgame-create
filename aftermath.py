"""Spatial aftermath clues: observations first, reconstructed paths afterwards."""
from functools import lru_cache
from math import hypot
from rooms import ROOMS
from pursuit import path_to
from pico2d import draw_rectangle
from ui import text

# Each clue has a walkable observation point and a physical route it helps explain.
TRACES = {
    'foyer': ('문턱의 겹친 발자국', (233, 210), ('안쪽에서 온 발자국이 현관 문턱을 향한다.', '들어올 때보다 발걸음 간격이 넓다. 돌아갈 길을 남겨 두었을 것이다.')),
    'banquet': ('의자 바깥의 커피 방울', (600, 430), ('커피 방울은 식탁 사이가 아니라 의자 바깥쪽으로 이어진다.', '잔을 든 사람은 식사 중인 손님들을 피해 움직인 듯하다.')),
    'kitchen': ('작업문 아래 수레 자국', (1300, 185), ('조리대 옆 바퀴 자국이 위쪽 작업문 아래까지 이어진다.', '문 너머에서 자국이 오른쪽으로 꺾인다. 손님용 동선은 아닌 듯하다.')),
    'study': ('보조문 쪽의 운반 흔적', (73, 840), ('잔받침과 같은 크기의 둥근 자국이 보조문 쪽 선반에 남아 있다.', '약 포장지가 있는 책상과 손님들이 있는 방 사이에 다른 운반 동선이 있다.')),
    'hall': ('끊긴 달리기 자국', (950, 850), ('빠른 발자국은 빈 잔이 놓인 자리 근처에서 멈춘다.', '누군가 이곳에서 멈춰 있던 동안이라면 옆을 지나갈 틈이 생겼을 것이다.')),
    'service': ('책장 사이 바닥의 마모', (425, 310), ('마모된 바닥은 두 책장의 서로 반대쪽을 돌아 이어진다.', '책장 뒤쪽에는 벽의 카메라가 바로 비추지 못하는 바닥이 있다.')),
    'security_lobby': ('가림막 옆 발끝 자국', (460, 320), ('발끝 자국이 가림막 가장자리에서 방향을 바꾼다.', '감시 범위 안으로 곧장 들어가기보다 잠시 몸을 숨겼던 듯하다.')),
    'security_room': ('단말 앞에 멈춘 자국', (710, 320), ('바닥 자국이 단말 앞에서 멈췄다가 돌아 나간다.', '단말의 카메라 점검과 금고 경보 점검은 서로 다른 기록에 남아 있다.')),
    'vault': ('금고에서 문으로 난 자국', (1340, 820), ('금고 앞의 발자국은 방문 쪽으로 길게 이어진다.', '보석을 손에 넣은 뒤에는 조사보다 탈출이 급했을 것이다.')),
}
ROUTES = {
    'foyer': ((233, 210), (233, 430)),
    'banquet': ((994, 270), (600, 430)),
    'kitchen': ((1340, 380), (1300, 185)),
    'study': ((350, 840), (73, 840)),
    'hall': ((950, 850), (750, 830)),
    'service': ((50, 245), (750, 245)),
    'security_lobby': ((50, 245), (750, 245)),
    'security_room': ((400, 370), (575, 190)),
    'vault': ((1325, 785), (1108, 779)),
}
DEDUCTIONS = (
    (frozenset(('banquet', 'study', 'hall')), '음료의 이동', ('잔이 빠진 자리, 약 포장지, 복도에 남은 빈 잔이 연결된다.', '음료 확보 뒤 약을 섞어 전달하는 순서였을 가능성이 있다.')),
    (frozenset(('kitchen', 'service', 'study')), '손님 동선 밖의 이동', ('작업문과 보조문 사이의 흔적이 연결된다.', '주방에서 위쪽으로 빠져 복도를 오른쪽으로 건넌 동선이 가능하다.')),
)


@lru_cache(None)
def reconstructed_path(room_name):
    start, end = ROUTES[room_name]
    room = ROOMS[room_name]
    a, b = room.point(*start), room.point(*end)
    return [a] + path_to(room_name, a, b)


def draw_footprints(room_name):
    route = reconstructed_path(room_name)
    spacing, remaining, count = 24.0, 0.0, 0
    for a, b in zip(route, route[1:]):
        length = hypot(b[0] - a[0], b[1] - a[1])
        if not length:
            continue
        while remaining <= length:
            t = remaining / length
            side = 4 if count % 2 else -4
            x = a[0] + (b[0] - a[0]) * t - (b[1] - a[1]) / length * side
            y = a[1] + (b[1] - a[1]) * t + (b[0] - a[0]) / length * side
            draw_rectangle(int(x - 2), int(y - 4), int(x + 2), int(y + 4), 168, 217, 231, filled=True)
            remaining += spacing
            count += 1
        remaining -= length


def draw_trace(room_name, revealed):
    label, point, _ = TRACES[room_name]
    x, y = ROOMS[room_name].point(*point)
    if revealed:
        draw_footprints(room_name)
    draw_rectangle(int(x - 9), int(y - 7), int(x - 3), int(y + 4), 170, 212, 229, filled=True)
    draw_rectangle(int(x + 2), int(y - 1), int(x + 8), int(y + 10), 170, 212, 229, filled=True)
    text(int(x - min(90, len(label)*6)), int(y + 29), label, 14, (192, 233, 245))
