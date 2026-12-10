"""Room/background + small amount of stage geometry and game flags."""
from dataclasses import dataclass, field
from rooms import ROOMS
from case_scenario import CaseScenario

DOOR_ESCAPE_GRACE = 1.0


@dataclass
class Stage:
    suspicion: int = 0
    security_disabled: bool = False
    athlete_unavailable: bool = False
    photographer_introduced: bool = False
    photographer_busy: bool = False
    photographer_remaining: float = 0.0
    safe_open: bool = False
    robbery_triggered: bool = False
    jewel_taken: bool = False
    jewel_witnessed: bool = False
    jewel_witnesses: set = field(default_factory=set)
    service_used: bool = False
    camera_disabled_used: bool = False
    case: CaseScenario = field(default_factory=CaseScenario)
    current_room: str = 'foyer'
    exit_attempted: bool = False
    warning_timer: float = 0.0
    invulnerability_timer: float = 0.0
    capture_grace: float = 0.0
    warning_message: str = ''
    preparation_remaining: float = 180.0
    difficulty: str = 'normal'
    preparation_finished: bool = False
    service_discovered: bool = False
    service_key_obtained: bool = False
    alarm_active: bool = False
    safe_open_remaining: float = 0.0
    observed_npcs: set = field(default_factory=set)
    observed_devices: set = field(default_factory=set)
    observed_cameras: set = field(default_factory=set)

    def observe_npc(self, character):
        self.observed_npcs.add(character)

    @property
    def safe_code(self):
        return self.case.code

    def observe_device(self, device):
        self.observed_devices.add(device)

    def observe_camera(self, room):
        self.observed_cameras.add(room)
        self.observe_device('camera')

    def take_service_key(self):
        if self.service_key_obtained:
            return False
        self.service_key_obtained = True
        return True

    @property
    def can_prepare(self):
        return not self.preparation_finished and self.preparation_remaining > 0

    def finish_preparation(self):
        self.preparation_finished = True

    def update(self, dt):
        if self.robbery_triggered and self.safe_open_remaining > 0:
            self.safe_open_remaining = max(0.0, self.safe_open_remaining - dt)
            if self.safe_open_remaining == 0:
                self.safe_open = True
        if self.photographer_remaining > 0:
            self.photographer_remaining = max(0.0, self.photographer_remaining - dt)
            if self.photographer_remaining == 0:
                self.photographer_busy = False
        if self.can_prepare:
            self.preparation_remaining = max(0.0, self.preparation_remaining - max(0.0, dt))
            if self.preparation_remaining == 0:
                self.finish_preparation()
        self.warning_timer = max(0.0, self.warning_timer - dt)
        self.invulnerability_timer = max(0.0, self.invulnerability_timer - dt)
        self.capture_grace = max(0.0, self.capture_grace - dt)

    @property
    def room(self):
        return ROOMS[self.current_room]

    def can_move(self, x, y, radius=11):
        left, bottom, right, top = self.room.rect(self.room.floor)
        if not (left + radius <= x <= right - radius and
                bottom + radius <= y <= top - radius):
            return False
        return not self.room.blocks_furniture(x, y, radius)

    def discover_service(self):
        if not self.service_key_obtained:
            return False
        newly_found = not self.service_discovered
        self.service_discovered = True
        return newly_found

    def cross_door(self, player, dx, dy):
        for door in self.room.doors:
            if door.target == 'service' and not self.service_discovered:
                continue  # A closed work door must be investigated before entry.
            if door.reached(self.room, player.x, player.y, dx, dy):
                if door.target == 'outside':
                    self.exit_attempted = True
                    return False
                if self.current_room == 'service' or door.target == 'service':
                    self.service_used = True
                self.current_room = door.target
                player.x, player.y = self.room.point(*door.arrival)
                if self.robbery_triggered or self.jewel_witnessed:
                    self.capture_grace = DOOR_ESCAPE_GRACE
                return True
        return False

    @property
    def vault_restricted(self):
        return not (self.safe_open or self.security_disabled)

    def hazard_of(self, player):
        # Once the threat starts, capture replaces stealth suspicion.
        if self.robbery_triggered or self.jewel_witnessed:
            return None
        # A visitor is not suspicious just for being visible.
        if player.held_item == 'jewel':
            return ('stolen_jewel_visible', 2)
        if player.held_item == 'knife' and self.current_room != 'kitchen':
            return ('knife_outside_kitchen', 2)
        if self.current_room in ('vault', 'security_lobby', 'security_room') and self.vault_restricted:
            return ('restricted_study', 1)
        return None

    def notice(self, npc, player):
        if npc.room != self.current_room:
            return None
        if self.invulnerability_timer > 0:
            return None
        if self.photographer_busy and npc.character == 'photographer':
            return None
        # Approaching the owner with the knife is the route's E interaction;
        # the target must not penalise the player before they can trigger it.
        if (npc.character == 'owner' and self.current_room == 'vault' and
                player.held_item == 'knife'):
            return None
        hazard = self.hazard_of(player)
        if hazard is None or not npc.can_see(player):
            return None
        value = hazard[1]
        self.suspicion = min(4, self.suspicion + value)
        self.warning_timer = 1.8
        self.invulnerability_timer = npc.sensitivity['notice_cooldown']
        self.warning_message = f'{npc.display_name}에게 목격되었습니다!'
        if npc.sensitivity['heightened'] and not self.jewel_taken:
            npc.brain.begin_investigation(self.current_room, (player.x, player.y))
        return f'{npc.display_name}: 수상한 행동을 목격했습니다. (의심도 +{value})'

    def robbery_outcome(self):
        """Missing preparation creates live obstacles, never an instant loss."""
        if self.robbery_triggered:
            return True, '주인은 금고를 열고 있습니다.'
        self.robbery_triggered = True
        self.alarm_active = not self.security_disabled
        self.safe_open_remaining = 6.0 if self.alarm_active and not self.safe_open else 0.0
        self.safe_open = self.safe_open or not self.alarm_active
        obstacles = []
        if not self.athlete_unavailable:
            obstacles.append('선수가 소리를 듣고 달려옵니다' if 'athlete' in self.observed_npcs else '다급한 발소리가 가까워집니다')
        if not self.photographer_busy:
            obstacles.append('사진작가가 범행을 알아챘습니다' if 'photographer' in self.observed_npcs else '누군가 소란을 알아챘습니다')
        if self.alarm_active:
            obstacles.append('경보가 울립니다. 금고 개방까지 6초 동안 추적을 피하세요')
        return True, (' / '.join(obstacles) if obstacles else '주인이 금고를 열었습니다. 보석을 가져가세요.')
