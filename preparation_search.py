"""A suspicious visitor is followed using sightings, never hidden room changes."""
from math import hypot
from game_data import load_json
from pursuit import path_to, walkable

SETTINGS = load_json('game_settings.json')['preparation_search']


class PreparationSearch:
    def __init__(self, npc):
        self.npc = npc
        self.clear()

    @property
    def active(self):
        return self.phase is not None

    def clear(self):
        self.phase = None
        self.last_seen = None
        self.memory_remaining = self.search_remaining = self.replan = 0.0
        self.route, self.waypoints = [], []
        self.goal = None
        self.look_time = 0.0

    def remember(self, room, point):
        self.phase = 'tracking'
        self.last_seen = room, tuple(point)
        self.memory_remaining = float(SETTINGS['memory_seconds'])

    def perceive(self, stage, player):
        if not self.active:
            return
        n = self.npc
        if (stage.robbery_triggered or stage.jewel_taken or stage.jewel_witnessed or
                not n.visible or not n.working or n.sleeping or
                (n.character == 'photographer' and stage.photographer_busy)):
            self.clear()
        elif (n.room == stage.current_room and stage.hazard_of(player) is not None
              and n.can_see(player)):
            self.remember(stage.current_room, (player.x, player.y))
        elif self.phase == 'tracking':
            self.phase = 'last_seen'
            self.replan = 0.0

    def start_search(self):
        self.phase = 'searching'
        self.search_remaining = float(SETTINGS['search_seconds'])
        room, (x, y) = self.last_seen
        radius = float(SETTINGS['radius'])
        self.waypoints = [pt for pt in ((x + radius, y), (x, y + radius),
                                        (x - radius, y), (x, y - radius))
                          if walkable(room, *pt) and
                          path_to(room, (self.npc.x, self.npc.y), pt)]
        self.goal, self.route = None, []

    def step(self, dt):
        if not self.active:
            return False
        self.memory_remaining -= dt
        if self.memory_remaining <= 0 or self.npc.room != self.last_seen[0]:
            self.clear()
            return False
        if self.phase == 'searching':
            self.search_remaining -= dt
            self.look_time += dt
            if self.search_remaining <= 0:
                self.clear()
                return False
            goal = self.waypoints[0] if self.waypoints else (self.npc.x, self.npc.y)
        else:
            goal = self.last_seen[1]
        self.replan -= dt
        if (self.goal is None or self.replan <= 0 or
                hypot(goal[0] - self.goal[0], goal[1] - self.goal[1]) > 60):
            self.goal = goal
            self.route = path_to(self.npc.room, (self.npc.x, self.npc.y), goal)
            self.replan = .35
        self.npc.brain.move_along(self.route, goal, float(SETTINGS['speed']))
        arrived = hypot(self.npc.x - goal[0], self.npc.y - goal[1]) < 3
        if self.phase == 'last_seen' and (arrived or not self.route):
            self.start_search()
        elif self.phase == 'searching' and (arrived or not self.route):
            if self.waypoints:
                self.waypoints.pop(0)
                self.goal = None
            self.npc.sprite.set_facing(('left', 'up', 'right', 'down')[int(self.look_time * 2) % 4])
        return True
