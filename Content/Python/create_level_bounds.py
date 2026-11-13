"""
Create invisible Blocking Volume walls around the selected floor actor.

Select exactly one floor actor in the level (e.g. the LVL_Floor CubeGrid output),
then run this script. It spawns one BlockingVolume per edge listed in EDGES,
labelled "Wall_<edge>" and placed in the "LevelBounds" Outliner folder.
Re-running replaces the existing walls. One Ctrl+Z undoes the whole run.
"""

import unreal

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
WALL_HEIGHT = 300
WALL_THICKNESS = 50
EDGES = ["-X", "+X", "-Y", "+Y"]  # remove the edges you don't want

FOLDER_NAME = "LevelBounds"
LABEL_PREFIX = "Wall_"
LOG_PREFIX = "[LevelBounds]"


def log(msg):
    unreal.log(f"{LOG_PREFIX} {msg}")


def log_error(msg):
    unreal.log_error(f"{LOG_PREFIX} {msg}")


def get_floor(actor_subsystem):
    selected = actor_subsystem.get_selected_level_actors()
    if len(selected) != 1:
        log_error(f"Select exactly one floor actor (currently selected: {len(selected)}).")
        return None
    return selected[0]


def wall_box(edge, min_x, max_x, min_y, max_y, top_z):
    """Return (center, size) of the wall for the given edge as two (x, y, z) tuples.

    Each wall runs the full length of its edge, sits just outside the floor with its
    inner face on the floor edge, and has its bottom on the floor's top surface.
    """
    t = WALL_THICKNESS
    len_x = max_x - min_x
    len_y = max_y - min_y
    mid_x = (min_x + max_x) * 0.5
    mid_y = (min_y + max_y) * 0.5
    cz = top_z + WALL_HEIGHT * 0.5

    if edge == "-X":
        return (min_x - t * 0.5, mid_y, cz), (t, len_y, WALL_HEIGHT)
    if edge == "+X":
        return (max_x + t * 0.5, mid_y, cz), (t, len_y, WALL_HEIGHT)
    if edge == "-Y":
        return (mid_x, min_y - t * 0.5, cz), (len_x, t, WALL_HEIGHT)
    if edge == "+Y":
        return (mid_x, max_y + t * 0.5, cz), (len_x, t, WALL_HEIGHT)
    return None


def delete_existing_walls(actor_subsystem, floor):
    to_delete = []
    for actor in actor_subsystem.get_all_level_actors():
        if actor == floor:
            continue
        if (actor.get_actor_label().startswith(LABEL_PREFIX)
                and str(actor.get_folder_path()) == FOLDER_NAME):
            to_delete.append(actor)
    if to_delete:
        actor_subsystem.destroy_actors(to_delete)
    log(f"Deleted {len(to_delete)} existing wall(s).")


def spawn_wall(actor_subsystem, edge, center, size):
    zero_rot = unreal.Rotator(0.0, 0.0, 0.0)
    volume = actor_subsystem.spawn_actor_from_class(
        unreal.BlockingVolume, unreal.Vector(*center), zero_rot)
    if volume is None:
        log_error(f"Failed to spawn BlockingVolume for edge {edge}.")
        return None

    # Measure the volume's own brush at scale 1 instead of assuming its default size.
    volume.set_actor_scale3d(unreal.Vector(1.0, 1.0, 1.0))
    actor_loc = volume.get_actor_location()
    b_origin, b_extent = volume.get_actor_bounds(False)
    base_size = (b_extent.x * 2.0, b_extent.y * 2.0, b_extent.z * 2.0)
    if min(base_size) <= 0.0:
        log_error(f"Spawned BlockingVolume for edge {edge} has no brush geometry "
                  f"(bounds size {base_size}); cannot scale it.")
        actor_subsystem.destroy_actor(volume)
        return None

    # Offset of the brush centre from the actor pivot (at scale 1), in case it isn't centred.
    offset = (b_origin.x - actor_loc.x, b_origin.y - actor_loc.y, b_origin.z - actor_loc.z)

    scale = tuple(size[i] / base_size[i] for i in range(3))
    volume.set_actor_scale3d(unreal.Vector(*scale))

    # Place the pivot so the (scaled) brush centre lands exactly on the target centre.
    location = tuple(center[i] - offset[i] * scale[i] for i in range(3))
    volume.set_actor_location(unreal.Vector(*location), False, True)

    volume.set_actor_label(f"{LABEL_PREFIX}{edge}")
    volume.set_folder_path(FOLDER_NAME)
    return volume


def main():
    actor_subsystem = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    floor = get_floor(actor_subsystem)
    if floor is None:
        return

    invalid = [e for e in EDGES if e not in ("-X", "+X", "-Y", "+Y")]
    if invalid:
        log_error(f"Invalid entries in EDGES: {invalid}. Allowed: -X, +X, -Y, +Y.")
        return

    # Use world bounds, not Location: the CubeGrid output's pivot isn't at its geometry.
    origin, extent = floor.get_actor_bounds(False)
    if extent.x <= 0.0 or extent.y <= 0.0:
        log_error(f"Floor '{floor.get_actor_label()}' has empty bounds (extent {extent}).")
        return

    min_x, max_x = origin.x - extent.x, origin.x + extent.x
    min_y, max_y = origin.y - extent.y, origin.y + extent.y
    top_z = origin.z + extent.z

    log(f"Floor '{floor.get_actor_label()}': X [{min_x:.2f}, {max_x:.2f}], "
        f"Y [{min_y:.2f}, {max_y:.2f}], top Z {top_z:.2f}")

    with unreal.ScopedEditorTransaction("Create Level Bounds Walls"):
        delete_existing_walls(actor_subsystem, floor)

        for edge in EDGES:
            center, size = wall_box(edge, min_x, max_x, min_y, max_y, top_z)
            volume = spawn_wall(actor_subsystem, edge, center, size)
            if volume is None:
                continue

            loc = volume.get_actor_location()
            b_origin, b_extent = volume.get_actor_bounds(False)
            log(f"{volume.get_actor_label()}: location ({loc.x:.2f}, {loc.y:.2f}, {loc.z:.2f}), "
                f"size ({b_extent.x * 2:.2f}, {b_extent.y * 2:.2f}, {b_extent.z * 2:.2f}), "
                f"bottom Z {b_origin.z - b_extent.z:.2f}")

    log("Done.")


main()
