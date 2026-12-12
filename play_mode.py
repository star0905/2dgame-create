"""Mansion case with a fixed camera for each room."""
from math import hypot
from interaction import interaction_position
from phase_feedback import PhaseFeedback
from music import music
from run_history import history
from safe_keypad import button_at, draw_keypad
from camera_choice import button_at as camera_button_at, draw_choice as draw_camera_choice
from pause_menu import PauseMenu
from investigation import Investigation, CaseFile, SceneRecord
from pursuit import Pursuit
from result_mode import SUSPICION_FAILURE
from surveillance import Surveillance
from dialogue import (Dialogue, WELCOME, ATHLETE_REQUEST, ATHLETE_DRINK,
                      ATHLETE_SLEEP, ATHLETE_TESTIMONY, SECURITY, scene)
from game_data import load_json
from pico2d import clear_canvas, update_canvas, get_events, draw_rectangle, SDL_KEYDOWN, SDL_QUIT
from sdl2 import (SDLK_ESCAPE, SDLK_e, SDLK_q, SDLK_SPACE, SDLK_RETURN, SDLK_BACKSPACE,
                  SDLK_LEFT, SDLK_RIGHT, SDLK_UP, SDLK_DOWN,
                  SDL_MOUSEBUTTONDOWN, SDL_MOUSEMOTION, SDL_BUTTON_LEFT)
import game_world
import game_framework
import game_settings
from stage import Stage
from rooms import MansionMap, ROOMS, SCREEN_H
from player import Player, MOVE
from npc import NPC
from item import WorldItem, FixedProp, ITEM_LABELS
from sprite import ASSETS, image_for
from ui import text, text_width
from reconstruction import build_report
from player_records import records

INTERACT_RANGE = 74
interaction_choice = 0
interaction_context = None
FACING_VECTORS = {'up': (0, 1), 'down': (0, -1), 'left': (-1, 0), 'right': (1, 0)}
_WORLD_DATA = load_json('world.json')


def _patrol_for(character):
    config = next(npc for npc in _WORLD_DATA['npcs'] if npc['character'] == character)
    return [(room, tuple(point), wait) for room, point, wait in config.get('patrol', [])]


def init():
    global stage, player, npcs, items, props, message, input_code_mode, entered_code, msg_timer
    global notice_text, notice_timer, investigation, dialogue, pursuit, surveillance
    global safe_feedback, hovered_safe_key, ambience, interaction_choice, interaction_context
    global attempt_settings
    global camera_choices, camera_choice_index
    global pause_menu
    pause_menu = PauseMenu()
    camera_choices, camera_choice_index = (), 0
    interaction_choice, interaction_context = 0, None
    attempt_settings = (game_settings.difficulty, game_settings.preparation_seconds)
    history.start_attempt()
    investigation = Investigation(history.case)
    pursuit = Pursuit()
    surveillance = Surveillance()
    dialogue = Dialogue()
    dialogue.start(WELCOME)
    game_world.clear()
    stage = Stage(preparation_remaining=float(game_settings.preparation_seconds),
                  difficulty=game_settings.difficulty, case=history.case)
    ambience = PhaseFeedback(stage)
    game_world.add_object(MansionMap(stage), 0)
    player = Player(stage)
    npcs = [
        NPC(config['character'], config['display_name'], config['room'],
            [tuple(point) for point in config['path']], config['speed'],
            difficulty=stage.difficulty)
        for config in _WORLD_DATA['npcs']
    ]
    for npc in npcs:
        patrol = _patrol_for(npc.character)
        if patrol:
            npc.set_patrol(patrol)
    items = []
    for config in _WORLD_DATA['items']:
        room = ROOMS[config['room']]
        point = room.point(*config['point'])
        display_position = (room.point(*config['display_position'])
                            if 'display_position' in config else None)
        items.append(WorldItem(
            config['item_name'], config['room'], *point,
            display_position=display_position,
            interaction_surface=config.get('interaction_surface')))
    props = [
        FixedProp(config['name'], config['room'],
                  *ROOMS[config['room']].point(*config['point']), config['label'],
                  interaction_surface=config.get('interaction_surface'),
                  display_position=(ROOMS[config['room']].point(*config['display_position'])
                                    if 'display_position' in config else None))
        for config in _WORLD_DATA['props']
    ]
    for obj in npcs + [player]:
        game_world.add_object(obj, 1)
    message = '종이 묶음을 [E]로 획득하고 [H]로 현장을 조사해 보세요. 목표는 보석 확보와 탈출입니다.'
    msg_timer = 15
    notice_text = ''
    notice_timer = 0
    input_code_mode = False
    entered_code = ''
    safe_feedback = ''
    hovered_safe_key = None


def finish():
    music.stop()
    for npc in npcs:
        npc.brain.close()
    game_world.clear()


def _say(value, seconds=6):
    global message, msg_timer
    message, msg_timer = value, seconds


def _speak(lines):
    player.keys.clear()
    dialogue.start(lines)


def _end(won, reason, *, abandoned=False):
    import result_mode
    if not history.active:
        return
    report = build_report(stage, investigation) if won and not abandoned else None
    records.record_result(won, history.seconds, difficulty=attempt_settings[0],
                          preparation_seconds=attempt_settings[1],
                          complete=report is not None and report.complete, abandoned=abandoned)
    summary = history.finish_attempt(won, abandoned=abandoned)
    result_mode.configure(won, reason, abandoned=abandoned, summary=summary, report=report,
                          record_context=attempt_settings)
    game_framework.change_mode(result_mode)


def _observe_current_room():
    """Only record entities that are actually displayed in the live room."""
    if investigation.active:
        return
    for npc in npcs:
        if npc.visible and npc.room == stage.current_room:
            stage.observe_npc(npc.character)
    for prop in props:
        if prop.visible and prop.room == stage.current_room:
            if prop.name == 'alarm':
                stage.observe_device('alarm')
            elif prop.name == 'camera_console':
                stage.observe_device('camera')
    for camera in surveillance.cameras:
        if camera.room == stage.current_room:
            stage.observe_camera(camera.room)


def _known_status_entries():
    entries = []
    if 'athlete' in stage.observed_npcs:
        entries.append('선수: ' + ('수면 중' if stage.athlete_unavailable else '활동 중'))
    if 'alarm' in stage.observed_devices:
        state = '경보 발생' if stage.alarm_active else ('점검 중' if stage.security_disabled else '작동 중')
        entries.append('금고 경보: ' + state)
    if 'photographer' in stage.observed_npcs:
        state = f'카메라 점검 {stage.photographer_remaining:.0f}초' if stage.photographer_busy else '촬영 중'
        entries.append('사진작가: ' + state)
    return entries


def _interaction_candidates():
    facing_x, facing_y = FACING_VECTORS[player.sprite.facing]
    candidates = []
    for obj in npcs + items + props + investigation.files + investigation.documents:
        if obj.room != stage.current_room or not obj.visible:
            continue
        target_x, target_y = interaction_position(obj, player.x, player.y)
        dx, dy = target_x - player.x, target_y - player.y
        distance = hypot(dx, dy)
        if distance <= INTERACT_RANGE:
            # A modest preference for facing the target helps with nearby
            # objects without making interactions depend on an exact angle.
            alignment = (dx * facing_x + dy * facing_y) / max(1, distance)
            score = distance - 16 * alignment
            if getattr(obj, 'interaction_surface', None) is not None:
                visible = getattr(obj, 'display_position', None)
                if visible is None:
                    visible = (getattr(obj, 'display_x', obj.x), getattr(obj, 'display_y', obj.y))
                # Several objects may share one table: prefer the visible item nearby.
                score += min(14, .1 * hypot(visible[0] - player.x, visible[1] - player.y))
            candidates.append((score, obj))
    return [candidate[1] for candidate in sorted(candidates, key=lambda candidate: candidate[0])]


def _nearest_interactable():
    global interaction_choice, interaction_context
    candidates = _interaction_candidates()
    context = (stage.current_room, round(player.x / 8), round(player.y / 8),
               player.sprite.facing, tuple(id(obj) for obj in candidates))
    if context != interaction_context:
        interaction_choice, interaction_context = 0, context
    return candidates[interaction_choice % len(candidates)] if candidates else None


def _cycle_interactable():
    global interaction_choice
    _nearest_interactable()
    candidates = _interaction_candidates()
    if candidates:
        interaction_choice = (interaction_choice + 1) % len(candidates)


def _interaction_hint(target):
    if isinstance(target, CaseFile):
        return '[E] 현장 조사 자료 획득'
    if isinstance(target, NPC):
        return f'[E] {target.display_name} 대화'
    if isinstance(target, WorldItem):
        if {player.held_item, target.item_name} == {'coffee', 'sleeping_pills'}:
            return '[E] 상호작용'
        return f'[E] {ITEM_LABELS[target.item_name]} 줍기'
    return f'[E] {target.label} 조사'


def _interact_npc(npc):
    global camera_choices, camera_choice_index
    _observe_current_room()
    stage.observe_npc(npc.character)
    if not stage.can_prepare and npc.character in ('athlete', 'it_expert', 'photographer', 'chef'):
        _speak((('상황', '준비가 종료되었습니다. 남은 준비 상태로 범행을 진행해야 합니다.'),))
        return
    if npc.character == 'athlete':
        if npc.sleeping:
            _speak((('상황', '박준혁은 잠들어 있다. 말을 걸어도 대답하지 않는다.'),))
        elif player.held_item == 'sleeping_coffee':
            player.drop()
            npc.sleeping = True
            npc.visible = False
            npc.working = False
            stage.athlete_unavailable = True
            _speak(ATHLETE_SLEEP)
        elif player.held_item == 'sleeping_pills':
            _speak((('박준혁 (운동선수)', '약은 필요 없어. 마실 거 있으면 좀 부탁할게.'),))
        elif player.held_item == 'coffee':
            player.drop()
            _speak(ATHLETE_DRINK + (('상황', '박준혁은 커피를 마시고 다시 복도를 지킨다.'),))
        elif player.held_item == 'protein':
            _speak((('박준혁 (운동선수)', '프로틴은 괜찮아. 지금은 마실 게 좀 필요해.'),))
        else:
            _speak(ATHLETE_REQUEST)
    elif npc.character == 'it_expert':
        stage.security_disabled = True
        _speak(SECURITY)
    elif npc.character == 'photographer':
        if stage.photographer_busy:
            _speak(scene('PHOTOGRAPHER_BUSY'))
            return
        if not stage.photographer_introduced:
            stage.photographer_introduced = True
            _speak(scene('PHOTOGRAPHER_GREETING'))
            return
        choices = tuple(c.room for c in surveillance.cameras if c.room in stage.observed_cameras)
        if not choices:
            _speak(scene('PHOTOGRAPHER_NO_CAMERA'))
            return
        camera_choices, camera_choice_index = choices, 0
        player.keys.clear()
    elif npc.character == 'planner':
        _speak((('한지우 (파티 총무)', '개관 행사 때는 손님이 정말 많았지. 그때 준비하던 기록도 아직 여기저기 남아 있을 거야.'),))
    elif npc.character == 'chef':
        if player.held_item is None:
            player.pickup('coffee')
            _speak((('서유진 (요리사)', '커피 한 잔 준비해 드릴게요. 더 필요하면 다시 말씀하세요.'),))
        else:
            _speak((('서유진 (요리사)', '커피가 필요하시면 손을 비우고 말씀해 주세요. 주방 기구는 제자리에 두세요.'),))
    elif npc.character == 'owner':
        if player.held_item == 'knife':
            # The threat is a separate game event, not a regular suspicion trigger.
            player.drop()
            stage.finish_preparation()
            ambience.sync(stage)
            passed, explanation = stage.robbery_outcome()
            pursuit.start(stage, npcs)
            if passed:
                _say('강도 이벤트 성공: ' + explanation, 10)
            else:
                _end(False, explanation)
        else:
            _say('김재현: 보석은 복도 끝 금고실에 있어. 함부로 들어가지는 마.')


def _interact_prop(prop):
    global input_code_mode, entered_code, safe_feedback, hovered_safe_key
    _observe_current_room()
    if prop.name in ('work_door_kitchen', 'work_door_study'):
        if not stage.service_key_obtained:
            _speak(scene('SERVICE_DOOR_LOCKED'))
        elif stage.discover_service():
            _speak(scene('SERVICE_UNLOCK'))
        else:
            _speak(scene('SERVICE_ALREADY_OPEN'))
    elif prop.name == 'service_key_drawer':
        if stage.take_service_key():
            investigation.collect_record('service_key')
            _speak(scene('SERVICE_KEY_FOUND'))
        else:
            _speak(scene('SERVICE_KEY_EMPTY'))
    elif prop.name == 'safe':
        if stage.safe_open:
            if stage.jewel_taken:
                _say('금고는 열려 있고 보석은 이미 가져갔습니다.')
            elif player.pickup('jewel'):
                stage.jewel_taken = True
                _jewel_acquired()
            else:
                _say('보석을 들려면 현재 물건을 [Q]로 내려놓으세요.')
        elif stage.robbery_triggered:
            _say(f'금고 개방 중입니다. 남은 시간 {stage.safe_open_remaining:.1f}초. 접근하는 사람들을 피하세요.', 5)
        else:
            input_code_mode = True
            entered_code = ''
            safe_feedback = ''
            hovered_safe_key = None
            player.keys.clear()
            _say('월 / 일 네 자리를 클릭하거나 숫자키로 입력하세요.')
            if 'opening_plaque' not in investigation.records:
                _, label, lines = investigation.collect_record('opening_plaque')
                _speak(tuple((label, line) for line in lines) +
                       (('상황', '명판의 문구를 수첩에 기록했다.'),))
    elif prop.name == 'camera_console':
        if stage.can_prepare:
            surveillance.disable()
            stage.camera_disabled_used = True
            investigation.collect_record('camera_maintenance')
            _say('감시 카메라가 45초 동안 정지합니다. 금고 경보와는 별개입니다.', 8)
        else:
            _say('준비가 끝나 카메라 점검 설정을 바꿀 수 없습니다.', 5)
    elif prop.name == 'alarm':
        _say('경보 장치의 점검용 덮개가 열려 있다.')
    elif prop.name == 'cake':
        _say('테이블 위에 케이크와 접시들이 준비되어 있다.')


def interact():
    target = _nearest_interactable()
    if target is None:
        _say('대상에게 조금 더 가까이 가세요. 상호작용할 수 있으면 [E]가 표시됩니다.', 2.5)
        return
    if isinstance(target, SceneRecord):
        _, label, lines = investigation.collect_record(target.record_id)
        _speak(tuple((label, line) for line in lines) +
               (('상황', '내용을 수첩에 기록했다. [N]으로 다시 볼 수 있다.'),))
    elif isinstance(target, CaseFile):
        target.visible = False
        investigation.charges += 1
        if not investigation.material_intro_seen:
            investigation.material_intro_seen = True
            _speak(scene('CASE_FILE_INTRO'))
        else:
            _say('현장 조사 자료 1개 획득. 원하는 방에서 [H]로 사용하세요.', 9)
    elif isinstance(target, NPC):
        _interact_npc(target)
    elif isinstance(target, WorldItem):
        if not stage.can_prepare and target.item_name != 'jewel' and not target.dropped:
            _say('준비가 종료되어 도구를 얻거나 조합할 수 없습니다.', 5)
            return
        if {player.held_item, target.item_name} == {'coffee', 'sleeping_pills'}:
            if not stage.can_prepare:
                _say('준비가 종료되어 새 조합을 만들 수 없습니다.', 5)
                return
            player.held_item = 'sleeping_coffee'
            target.visible = False
            _say('커피와 수면제를 조합했습니다.', 8)
        elif player.pickup(target.item_name):
            target.visible = False
            if target.item_name == 'jewel':
                stage.jewel_taken = True
                _jewel_acquired()
            else:
                _say(f'{ITEM_LABELS[target.item_name]} 획득.')
        else:
            _say('손에는 물건을 하나만 들 수 있습니다. [Q]로 내려놓으세요.')
    else:
        _interact_prop(target)


def _resume_photographer():
    next(npc for npc in npcs if npc.character == 'photographer').set_patrol(
        _patrol_for('photographer'))


def _jewel_acquired():
    pursuit.start(stage, npcs)
    if pursuit.active:
        _say('보석을 가져가자 저택 곳곳에서 다급한 발소리가 들립니다! 현관으로 탈출하세요.', 10)
    else:
        _say('보석 획득! 현관을 거쳐 저택 밖으로 나가세요.', 9)


def _apply_safe_action(action):
    global input_code_mode, entered_code, safe_feedback, hovered_safe_key
    if action is None:
        return
    if action in '0123456789' and len(action) == 1:
        if len(entered_code) < 4:
            entered_code += action
            safe_feedback = ''
    elif action == 'delete':
        entered_code = entered_code[:-1]
        safe_feedback = ''
    elif action == 'confirm':
        if len(entered_code) < 4:
            safe_feedback = '네 자리를 모두 입력해 주세요.'
            return
        if entered_code == stage.safe_code:
            stage.finish_preparation()
            ambience.sync(stage)
            stage.safe_open = True
            input_code_mode = False
            entered_code = ''
            safe_feedback = ''
            hovered_safe_key = None
            player.keys.clear()
            _say('비밀번호가 일치합니다. 금고가 열렸습니다. [E]로 보석을 가져가세요.')
        else:
            entered_code = ''
            safe_feedback = '비밀번호가 일치하지 않습니다.'
    elif action == 'close':
        input_code_mode = False
        entered_code = ''
        safe_feedback = ''
        hovered_safe_key = None
        player.keys.clear()


def _handle_safe_input(event):
    global hovered_safe_key
    if event.type in (SDL_MOUSEBUTTONDOWN, SDL_MOUSEMOTION):
        x, y = event.x, SCREEN_H - 1 - event.y
        hovered_safe_key = button_at(x, y)
        if event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT:
            _apply_safe_action(hovered_safe_key)
        return
    if event.type != SDL_KEYDOWN:
        return
    key = event.key
    if ord('0') <= key <= ord('9'):
        _apply_safe_action(chr(key))
    elif key == SDLK_BACKSPACE:
        _apply_safe_action('delete')
    elif key in (SDLK_RETURN, SDLK_SPACE):
        _apply_safe_action('confirm')
    elif key == SDLK_ESCAPE:
        _apply_safe_action('close')


def _choose_camera(room):
    global camera_choices, camera_choice_index
    choices = camera_choices
    camera_choices, camera_choice_index = (), 0
    player.keys.clear()
    if room == 'cancel':
        _say('카메라 점검 요청을 보류했습니다.')
        return
    if (room not in choices or room not in stage.observed_cameras or
            not stage.can_prepare or stage.photographer_busy):
        return
    inspection = _WORLD_DATA['photographer_inspection']
    npc = next(n for n in npcs if n.character == 'photographer')
    stage.photographer_busy = True
    stage.photographer_remaining = float(inspection['duration'])
    npc.set_patrol([(room, tuple(inspection['points'][room]), float(inspection['duration']))])
    npc.working = True
    _speak(scene('PHOTOGRAPHER_REQUEST', room=ROOMS[room].label))


def _handle_camera_choice(event):
    global camera_choice_index
    if event.type in (SDL_MOUSEBUTTONDOWN, SDL_MOUSEMOTION):
        name = camera_button_at(event.x, SCREEN_H - 1 - event.y, camera_choices)
        if name is not None:
            camera_choice_index = len(camera_choices) if name == 'cancel' else camera_choices.index(name)
            if event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT:
                _choose_camera(name)
    elif event.type == SDL_KEYDOWN:
        if event.key == SDLK_ESCAPE:
            _choose_camera('cancel')
        elif event.key in (SDLK_UP, SDLK_DOWN):
            camera_choice_index = (camera_choice_index + (1 if event.key == SDLK_DOWN else -1)) % (len(camera_choices) + 1)
        elif event.key in (SDLK_RETURN, SDLK_SPACE):
            _choose_camera(camera_choices[camera_choice_index] if camera_choice_index < len(camera_choices) else 'cancel')


def _open_pause():
    player.keys.clear()
    pause_menu.open()


def _apply_pause_action(action):
    pause_menu.close()
    player.keys.clear()
    if action == 'continue':
        return
    history.reset()
    if action == 'restart':
        import intro_mode
        game_framework.change_mode(intro_mode)
    elif action == 'title':
        import title_mode
        game_framework.change_mode(title_mode)
    elif action == 'quit':
        game_framework.quit_game()


def handle_events():
    for event in get_events():
        if event.type == SDL_QUIT:
            game_framework.quit_game()
            return
        if event.type == SDL_KEYDOWN and music.handle_key(event.key):
            continue
        if pause_menu.active:
            action = pause_menu.handle_event(event)
            if action:
                _apply_pause_action(action)
                if action != 'continue':return
            continue
        if dialogue.active:
            if event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE:
                _open_pause()
                continue
            if event.type == SDL_KEYDOWN and event.key in (SDLK_RETURN, SDLK_SPACE, SDLK_e):
                dialogue.advance()
                player.keys.clear()
            continue
        if camera_choices:
            _handle_camera_choice(event)
            continue
        if investigation.notebook:
            if event.type == SDL_KEYDOWN:
                if event.key in (ord('n'), SDLK_ESCAPE):
                    investigation.notebook = False
                    player.keys.clear()
                elif event.key in (ord('a'), ord('w'), SDLK_LEFT, SDLK_UP):
                    investigation.note_page -= 1
                elif event.key in (ord('d'), ord('s'), SDLK_RIGHT, SDLK_DOWN):
                    investigation.note_page += 1
            continue
        if investigation.active:
            player.handle_event(event)
            if event.type == SDL_KEYDOWN:
                if event.key in (ord('h'), SDLK_ESCAPE):
                    investigation.close(player)
                elif event.key == ord('n'):
                    investigation.notebook = True
                    player.keys.clear()
                elif event.key == SDLK_e:
                    response = investigation.inspect(stage.current_room)
                    _say(response, 8)
                    if stage.current_room == 'hall' and 'athlete' in stage.observed_npcs and investigation.last_inspected_kind == 'evidence' and response.startswith('흔적을 수첩'):
                        _speak(ATHLETE_TESTIMONY)
            continue
        if input_code_mode:
            _handle_safe_input(event)
            continue
        if event.type == SDL_KEYDOWN and event.key == 9:  # SDL Tab
            _cycle_interactable()
            continue
        player.handle_event(event)
        if event.type == SDL_KEYDOWN:
            if event.key == ord('h'):
                _say(investigation.open_scene(stage.current_room, player), 8)
                continue
            if event.key == ord('n'):
                investigation.notebook = True
                player.keys.clear()
                continue
            if event.key == SDLK_ESCAPE:
                _open_pause()
                return
            if event.key == SDLK_e:
                interact()
                if game_framework.current_mode is not None and game_framework.current_mode.__name__ == 'result_mode':
                    return
            elif event.key == SDLK_q:
                old = player.drop()
                if old:
                    items.append(WorldItem(old, stage.current_room, player.x, player.y, dropped=True))
                    _say(f'{ITEM_LABELS[old]} 내려놓음')


def update():
    global msg_timer, notice_text, notice_timer
    dt = game_framework.frame_time
    if pause_menu.active:
        music.update(dt)
        return
    ambience.update(dt, stage)
    _observe_current_room()
    if dialogue.active:
        return
    if investigation.notebook or input_code_mode or camera_choices:
        return
    if investigation.active:
        # The detective moves independently within this room.
        x, y = investigation.x, investigation.y
        vx = int(any(k in player.keys for k in MOVE['right'])) - int(any(k in player.keys for k in MOVE['left']))
        vy = int(any(k in player.keys for k in MOVE['up'])) - int(any(k in player.keys for k in MOVE['down']))
        distance = max(1, hypot(vx, vy))
        nx = x + vx / distance * player.speed * dt
        ny = y + vy / distance * player.speed * dt
        if stage.can_move(nx, y):
            x = nx
        if stage.can_move(x, ny):
            y = ny
        if vx:
            investigation.detective.set_facing('right' if vx > 0 else 'left')
        elif vy:
            investigation.detective.set_facing('up' if vy > 0 else 'down')
        investigation.detective.update(dt, bool(vx or vy))
        investigation.x, investigation.y = x, y
        return
    history.update(dt)
    was_preparing = stage.can_prepare
    photographer_was_busy = stage.photographer_busy
    safe_was_open = stage.safe_open
    stage.update(dt)
    ambience.sync(stage)
    if not safe_was_open and stage.safe_open and stage.robbery_triggered:
        _say('금고가 열렸습니다. [E]로 보석을 가져갈 수 있습니다.', 8)
    if photographer_was_busy and not stage.photographer_busy and not stage.robbery_triggered:
        _resume_photographer()
        if 'photographer' in stage.observed_npcs:
            _say(scene('PHOTOGRAPHER_RETURN')[0][1], 6)
    if was_preparing and not stage.can_prepare:
        _say('준비 시간이 끝났습니다. 이제 남은 상황에서 행동해야 합니다.', 10)
    room_before = stage.current_room
    for npc in npcs:
        npc.perception_context = (stage, player)
    game_world.update(dt)
    _observe_current_room()
    msg_timer = max(0, msg_timer - dt)
    notice_timer = max(0, notice_timer - dt)
    if stage.current_room != room_before:
        notice_timer = 0
    witness_notice = pursuit.observe_jewel(stage, player, npcs)
    if witness_notice:
        _say(witness_notice, 8)
        notice_text, notice_timer = witness_notice, 4
    if stage.exit_attempted:
        stage.exit_attempted = False
        if player.held_item == 'jewel':
            _end(True, build_report(stage, investigation).ending)
        else:
            _end(False, '만약 범인에게 이럴 용기가 있었더라면 좋았을 텐데.', abandoned=True)
        return
    camera_notice = surveillance.update(dt, stage, player)
    if camera_notice:
        notice_text, notice_timer = camera_notice, 4
    if stage.suspicion >= 4:
        _end(False, SUSPICION_FAILURE)
        return
    pursuit.start(stage, npcs)
    captor = pursuit.update(dt, stage, player)
    if captor is not None:
        _end(False, f'{captor.display_name}에게 붙잡혔습니다. 이 동선이었다면 범인은 현관에 도착하지 못했겠군요. 다른 탈출 방법을 생각해 봐야겠습니다.')
        return
    if not stage.robbery_triggered:
        for npc in npcs:
            notice = stage.notice(npc, player)
            if notice:
                notice_text = notice
                notice_timer = 4
                if stage.suspicion >= 4:
                    _end(False, SUSPICION_FAILURE)
                    return


def draw():
    _observe_current_room()
    clear_canvas()
    draw_rectangle(0, 0, 959, 639, 12, 11, 13, 255, filled=True)
    game_world.world[0][0].draw()
    objects = [obj for obj in npcs + items + props + investigation.files + investigation.documents
               if obj.room == stage.current_room and obj.visible]
    if investigation.active:
        investigation.draw_scene(stage.current_room)
    else:
        surveillance.draw(stage.current_room)
        for obj in sorted(objects + [player], key=lambda actor: actor.y, reverse=True):
            if isinstance(obj, FixedProp) and obj.name.startswith('work_door_'):
                continue  # The background door and its caption already show this prop.
            obj.draw()

    if not investigation.active:
        target = _nearest_interactable()
        if isinstance(target, (WorldItem, SceneRecord)):
            display = getattr(target, 'display_position', None)
            if display is None:
                display = ((target.display_x, target.display_y + 11) if isinstance(target, SceneRecord)
                           else (target.x, target.y + 12))
            x, y = map(int, display)
            draw_rectangle(x - 20, y - 20, x + 20, y + 20, 237, 204, 123)
        ambience.draw(stage.room)
    for door in stage.room.doors:
        x, y = door.caption_position(stage.room)
        restricted = door.target in ('vault', 'security_lobby', 'security_room') and stage.vault_restricted
        destination = '경비 구역' if door.target == 'security_lobby' else ROOMS.get(door.target, stage.room).label
        label = destination + ' · 출입 제한' if restricted else door.label
        if door.target == 'service':
            label = '사용인 복도' if stage.service_discovered else ('작업용 문' if stage.current_room == 'kitchen' else '보조문')
        label_color = (255, 169, 151) if restricted else (251, 223, 153)
        label_width = text_width(label, 15)
        width = label_width + 16
        x = max(22 + width / 2, min(938 - width / 2, x))
        draw_rectangle(int(x - width / 2), int(y - 12), int(x + width / 2),
                       int(y + 13), 31, 24, 23, 245, filled=True)
        text(int(x - label_width / 2), int(y + 1), label, 15, label_color)

    image_for(ASSETS / 'rooms' / 'trim.png').draw(480, 590, 920, 6)
    period = '사건 이후' if investigation.active else '범행 재현'
    text(24, 624, f'{period}  ·  {stage.room.label}', 22, (255, 243, 207))
    text(765, 623, f'의심도  {stage.suspicion} / 4', 19,
         (249, 151, 154) if stage.suspicion >= 3 else (253, 240, 190))
    pursuit_phase = '개방 대기' if stage.safe_open_remaining > 0 else ('보석 확보' if not stage.jewel_taken else '탈출')
    if stage.jewel_witnessed and not stage.robbery_triggered:
        pursuit_phase = '보석 목격 · 탈출'
    phase = ('추적 중 · ' + pursuit_phase) if pursuit.active else ('준비 ' + game_settings.clock(stage.preparation_remaining) if stage.can_prepare else '● 준비 종료')
    text(390, 622, f'{game_settings.LABELS[stage.difficulty]} · {phase}', 19,
         (255, 117, 108) if not stage.can_prepare else ((255, 159, 137) if stage.preparation_remaining <= 30 else (255, 231, 177)))
    if surveillance.disabled_remaining > 0 and 'camera' in stage.observed_devices:
        text(24, 590, f'카메라 정지 {surveillance.disabled_remaining:.0f}초', 15, (153, 215, 188))
    if notice_timer > 0:
        text(280, 590, notice_text, 14, (249, 151, 145))
    if not investigation.active:
        entries = _known_status_entries()
        if entries or pursuit.active:
            draw_rectangle(20, 95, 940, 121, 29, 23, 22, filled=True)
        if entries:
            warning = ('photographer' in stage.observed_npcs and 0 < stage.photographer_remaining <= 10)
            text(28, 112, '   |   '.join(entries), 15, (255, 159, 137) if warning else (238, 212, 177))
        if pursuit.active:
            known = sum(n.character in stage.observed_npcs for n in pursuit.pursuers)
            label = f'목격 추적 {known}명' if known else '주변 발소리'
            text(805, 112, label, 15, (249, 151, 145))
        if stage.safe_open_remaining > 0:
            text(340, 480, f'금고 개방 중  {stage.safe_open_remaining:.1f}초', 19, (255, 151, 122))
    draw_rectangle(0, 0, 959, 93, 29, 23, 22, 255, filled=True)
    held = ITEM_LABELS.get(player.held_item, '없음')
    text(24, 82, f'소지품  {held}', 17, (251, 222, 157))
    if not input_code_mode and not investigation.active:
        target = _nearest_interactable()
        if target is not None:
            hint = _interaction_hint(target)
            if len(_interaction_candidates()) > 1:
                hint += '  [Tab] 대상 변경'
            text(310, 82, hint, 17, (255, 230, 160))
    text(24, 53, message if msg_timer > 0 else '보석을 확보해 현관으로 돌아가세요.', 17)
    text(24, 22, f'이동 WASD / 방향키   E 조사   Q 내려놓기   H 현장 조사 ({investigation.charges})   N 수첩   M 음악 / - + 음량   Esc 일시정지', 14, (205, 192, 180))
    if investigation.active:
        text(310, 82, '[E] 흔적 조사    [H / Esc] 재현으로 복귀', 17, (173, 228, 250))
    # Clue speech belongs above door captions and HUD; modal windows remain on top.
    if investigation.active:
        investigation.draw_scene_overlay(stage.current_room)
    if investigation.notebook:
        investigation.draw_notebook()
    if input_code_mode:
        draw_keypad(entered_code, safe_feedback, hovered_safe_key)
    if camera_choices:
        draw_camera_choice(camera_choices, camera_choice_index)
    if dialogue.active:
        dialogue.draw()
    if pause_menu.active:
        pause_menu.draw()
    update_canvas()
