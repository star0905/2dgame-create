"""All mansion NPCs use the same animated class with different data."""
from math import hypot
from sprite import SpriteAnimator
from ui import text, text_width
from rooms import ROOMS, SCREEN_W
from pursuit import clear_segment
from npc_ai import NPCBrain
from game_settings import npc_sensitivity


class NPC:
    def __init__(self, character, display_name, room, path, speed=55, *, difficulty='normal'):
        self.character = character
        self.display_name = display_name
        self.speed = speed
        self.difficulty = difficulty
        self.sensitivity = npc_sensitivity(character, difficulty)
        self.sprite = SpriteAnimator(character, fps=6)
        self.working = True
        self.visible = True
        self.sleeping = False
        self.pursuing = False
        self.perception_context = (None, None)
        self.patrol = []
        self.patrol_index = 0
        self.patrol_wait = 0.0
        self.patrol_route = []
        self.move_to_room(room, path)
        self.brain = NPCBrain(self)
        self.bt = self.brain.tree

    def move_to_room(self, room, path):
        self.room = room
        self.path = [ROOMS[room].point(*point) for point in path]
        self.x, self.y = self.path[0]
        self.path_index = 0

    def update(self, dt):
        if self.pursuing:
            return  # The pursuit manager ticks this same tree after player movement.
        self.brain.tick(dt, *self.perception_context)

    def update_local_movement(self, dt):
        if not self.working or not self.path:
            self.sprite.update(dt, False)
            return
        tx, ty = self.path[self.path_index]
        dx, dy = tx - self.x, ty - self.y
        dist = hypot(dx, dy)
        if dist < max(3, self.speed * dt):
            self.x, self.y = tx, ty
            self.path_index = (self.path_index + 1) % len(self.path)
            self.sprite.update(dt, False)
            return
        dx, dy = dx / dist, dy / dist
        self.x += dx * self.speed * dt
        self.y += dy * self.speed * dt
        self.sprite.set_facing('right' if dx > 0 else 'left') if abs(dx) > abs(dy) else self.sprite.set_facing('up' if dy > 0 else 'down')
        self.sprite.update(dt, True)

    def set_patrol(self, stops):
        """Stops are (room, original-map point, seconds spent looking around)."""
        self.patrol = list(stops)
        self.patrol_index = 0
        self.patrol_wait = 0.0
        self.patrol_route = []
        self.brain.reset()

    def can_see(self, player):
        if not self.visible or not self.working or self.sleeping:
            return False
        dx, dy = player.x - self.x, player.y - self.y
        dist = hypot(dx, dy)
        if dist > self.sensitivity['sight_range'] or dist < 0.001:
            return False
        if not clear_segment(self.room, (self.x, self.y), (player.x, player.y)):
            return False
        dx, dy = dx / dist, dy / dist
        vec = {'down': (0, -1), 'up': (0, 1),
               'left': (-1, 0), 'right': (1, 0)}[self.sprite.facing]
        return dx * vec[0] + dy * vec[1] >= self.sensitivity['fov_min_dot']

    def draw(self):
        if not self.visible:
            return
        self.sprite.draw(self.x, self.y, 52, 74)
        name = self.display_name + (' · 추적 중!' if self.pursuing else (' · 수면 중 Zzz' if self.sleeping else ''))
        if not self.pursuing and not self.sleeping and self.brain.investigation.active:
            name += ' · 수색 중' if self.brain.investigation.phase == 'searching' else ' · 확인 중'
        heightened = self.sensitivity['heightened'] and not self.sleeping
        if heightened and not self.pursuing:
            name += ' · 경계형'
        color = (255, 184, 126) if heightened else (253, 249, 239)
        label_x = max(20, min(self.x - 52, SCREEN_W - 20 - text_width(name, 14)))
        text(int(label_x), int(self.y + 86), name, 14, color)
