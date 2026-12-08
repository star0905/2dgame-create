"""Shared interaction geometry for papers and items resting on furniture."""
def interaction_position(obj, player_x, player_y):
    surface = getattr(obj, 'interaction_surface', None)
    if surface is None:
        return obj.x, obj.y
    left, bottom, right, top = surface
    return max(left, min(player_x, right)), max(bottom, min(player_y, top))
