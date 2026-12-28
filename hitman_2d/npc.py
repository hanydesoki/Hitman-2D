import sys
import math
import random
import time
from typing import TypedDict, TYPE_CHECKING, Generator, NotRequired, Callable
from enum import Enum

import pygame
from pathfinding.finder.a_star import AStarFinder, DiagonalMovement
from pathfinding.core.grid import Grid, GridNode

from .transition_value import TransitionValue, TransitionRotation
from .bubble_popup_manager import BubblePopupManager
from .utilities import find_all_paths, get_from_dict
from .geometry import segments_intersect
from .settings import TILE_SIZE, ThrowUpAreaData, MUSIC_PARAMS
from .rating_system import EventName, RatingEvent


if TYPE_CHECKING: # Always false: Avoid circular loop so we can use it as type hinting
    from .game import Game
    from .weapon import Weapon
    from .game import Room, ExitArea
    from .door import Door
    from .food import Food
    from .container import Container

from .settings import NPCPathData, NPCActionType
    
class DisguiseData(TypedDict):
    name: str
    arm: pygame.Surface
    legs: pygame.Surface
    shoulder: pygame.Surface
    torso: pygame.Surface


class CharacterData(TypedDict):
    name: str
    face: pygame.Surface
    top_head: pygame.Surface
    
    
class FocusPosition(TypedDict):
    x: TransitionValue
    y: TransitionValue
    rotation: TransitionRotation
    
    
class AvailableActions(TypedDict):
    pass_door: NotRequired[Door]
    fiber_wire_npc: NotRequired[NPC]
    knock_out_npc: NotRequired[NPC]
    sedate_npc: NotRequired[NPC]
    lethal_poison_food: NotRequired[tuple[Food, int]]
    emetic_poison_food: NotRequired[tuple[Food, int]]
    sedate_poison_food: NotRequired[tuple[Food, int]]
    drag_body: NotRequired[NPC]
    release_body: NotRequired[NPC]
    swap_disguise: NotRequired[NPC]
    hide_body: NotRequired[tuple[Container, NPC]]
    exit_level: NotRequired[ExitArea]
    
class CompromiseInfo(TypedDict):
    time: int
    position: tuple[int, int]
    disguise: str
    room_id: str
    
class TrespassInfo(TypedDict):
    time: int
    room_id: str
    disguise: str
    count: int
    
class GameCharacter:
    
    drag_speed: float = 0.6
    walk_speed: float = 1.0
    run_speed: float = 2.0
    
    def __init__(
        self,
        game: "Game",
        x: float,
        y: float,
        rotation: int,
        disguise: DisguiseData,
        character: CharacterData,
        room_id: str,
        floor_id: str,
        is_target: bool = False,
        check_trespass: bool = False,
        paths: list[NPCPathData] = None,
        music_trigger: str | None = None,
        
        weapon: "Weapon" | None = None
    ):  
        self.game = game
        self.x = x
        self.y = y
        self.rotation = rotation
        self.disguise = disguise
        self.character = character
        self.room_id = room_id
        self.floor_id = floor_id
        self.is_target = is_target
        self.check_trespass = check_trespass
        self.original_path: list[NPCPathData] = (
            paths 
            or 
            [{
                "action_type": NPCActionType.wait, 
                "metadata": {}, 
                "position": [int(self.x), int(self.y)],
                "rotation": rotation,
                "time": -1
            }]
        )
        self.paths: list[NPCPathData] = self.original_path[:]
        self.music_trigger = music_trigger
        self.weapon = weapon
        
        self.door_transition: bool = False
        
        self.rect = self.character["top_head"].get_rect(center=(x, y))
        
        self.inconsious_surf: pygame.Surface = None
        self.udpate_inconsious_surf()
        
        self.inconsious: bool = False
        self.alive: bool = True
        self.sleeping: bool = False
        self.accidental_death: bool = False
        
        self.hidden: bool = False
        
        self.wait_time: int = 0
        self.is_waiting: bool = False
        
        self.vx: float = 0
        self.vy: float = 0
        
        self.busy_frame: int = 0
        self.max_busy_frame: int = 0
        
        self.bubble_popup_manager: BubblePopupManager = BubblePopupManager(self.game, self)
        
        self.focus_points: list[FocusPosition] = []
        self.current_pathfinding: list[pygame.Rect] = []
        self.room_to_traverse: list[str] = []
        self.target_room_position: tuple[float, float] = None
        
        # Only be True on the frame the player is spotted after a short period of time 
        # (if the player was not tracked at this point)
        self.just_spotted_player_short_term: bool = False 
        
        # Only be True on the frame the player is spotted after a long time 
        # (Only used to display a message on top of the head)
        self.just_spotted_player_long_term: bool = False
        
        self.just_spotted_body_found: NPC = None
        
        self.just_spotted_trespass: bool = False
        
        self.player_tracked: bool = False
        
        self.next_door: Door | None = None
        
        self.locked: bool = False
        
        self.dragged_body: "GameCharacter" | None = None
        
        self.metadata: dict = {}
        
        self._line_of_sight_points_debug: list[tuple[float, float, bool]] = []
        
        self.doing_illegal_action: bool = False
    
    def get_inconsious(self) -> None:
        if not self.inconsious:
            self.inconsious = True
            if self.music_trigger is not None and not self.is_target:
                self.game.play_music(self.music_trigger)
        
    def set_busy(self, busy_frames: int, illegal: bool = False) -> None:
        self.max_busy_frame = busy_frames
        self.busy_frame = busy_frames
        
        if illegal:
            self.doing_illegal_action = illegal
    
    def udpate_inconsious_surf(self) -> None:
        surf_head = self.character["face"].copy()
        surf_torso = self.disguise["torso"].copy()
        surf_legs = self.disguise["legs"].copy()
        
        self.inconsious_surf = pygame.Surface((
            max(surf_head.get_width(), surf_torso.get_width(), surf_legs.get_width()),
            surf_head.get_height() + surf_torso.get_height() + surf_legs.get_height()
        ))
        
        self.inconsious_surf.fill("black")
        
        top = 0
        for surf in [surf_head, surf_torso, surf_legs]:
            self.inconsious_surf.blit(
                surf, 
                (int(self.inconsious_surf.get_width() / 2 - surf.get_width() / 2), top)
            )
            top += surf.get_height()        
    
    def focus_position(self, 
        target_position: tuple[float, float], 
        target_rotation: float, 
        number_frames: int, 
        clear_queue: bool = False
    ) -> None:
        
        if clear_queue:
            self.focus_points.clear()
            
        if self.focus_points:
            start_x = self.focus_points[-1]["x"].end
            start_y = self.focus_points[-1]["y"].end
            start_rotation = self.focus_points[-1]["rotation"].end
        else:
            start_x = self.x
            start_y = self.y
            start_rotation = self.rotation
        
        self.focus_points.append({
            "x": TransitionValue(start_x, target_position[0], number_frames),
            "y": TransitionValue(start_y, target_position[1], number_frames), 
            "rotation": TransitionRotation(start_rotation, target_rotation, number_frames)
        })

    def draw(self) -> None:
        if not self.inconsious:
            top_head_surf = pygame.transform.rotate(self.character["top_head"], self.rotation)
            top_head_surf.set_colorkey("black")
            top_head_rect = top_head_surf.get_rect(center=self.rect.center)
            
            shoulder_surf = pygame.transform.rotate(self.disguise["shoulder"], self.rotation)
            shoulder_surf.set_colorkey("black")
            shoulder_rect = shoulder_surf.get_rect(center=self.rect.center)
            
            self.game.window.blit(shoulder_surf, self.game.camera.convert_pos(shoulder_rect.topleft))
            self.game.window.blit(top_head_surf, self.game.camera.convert_pos(top_head_rect.topleft))
            
            self.bubble_popup_manager.draw()
            
            # collision_rect = self.rect.copy()
            # collision_rect.topleft = self.game.camera.convert_pos(top_head_rect.topleft)
            # pygame.draw.rect(self.game.window, "green", collision_rect, width=1)
        else:
            rotated_surf = pygame.transform.rotozoom(self.inconsious_surf, (self.rotation + 180) % 360, 0.7)
            rotated_surf.set_colorkey("black")
            
            self.game.window.blit(
                rotated_surf,
                self.game.camera.convert_pos((int(self.x - rotated_surf.get_width() / 2), int(self.y - rotated_surf.get_height() / 2)))
            )
        
    def manage_movement(self) -> None:
        
        if self.locked: return
        
        if self.manage_focus_transitions(): return
        
        self.x += self.vx
        self.rect.centerx = self.x
        
        rect = self.check_collision()

        if rect is not None:
            if self.vx > 0:
                self.rect.right = rect.left
                self.x = self.rect.centerx
            elif self.vx < 0:
                self.rect.left = rect.right
                self.x = self.rect.centerx
                
        
        self.y += self.vy
        self.rect.centery = self.y
        
        rect = self.check_collision()
        
        if rect is not None:
            if self.vy > 0:
                self.rect.bottom = rect.top
                self.y = self.rect.centery
            elif self.vy < 0:
                self.rect.top = rect.bottom
                self.y = self.rect.centery
                
        
        
    def check_collision(self) -> pygame.Rect | None:
        for collision_rect in self.get_room_collision_rects():
            if self.rect.colliderect(collision_rect):
                return collision_rect
        
        return None
    
    def manage_focus_transitions(self) -> bool:
        
        if not self.focus_points: return False
        
        self.vx = 0
        self.vy = 0
        
        current_focus = self.focus_points[0]
        
        current_focus_done: bool = True
        
        current_focus["x"].udpate()
        self.x = current_focus["x"].value
        self.rect.centerx = self.x
        current_focus_done = current_focus_done and current_focus["x"].done
        
        current_focus["y"].udpate()
        self.y = current_focus["y"].value
        self.rect.centery = self.y
        current_focus_done = current_focus_done and current_focus["y"].done
        
        current_focus["rotation"].udpate()
        self.rotation = current_focus["rotation"].value
        current_focus_done = current_focus_done and current_focus["rotation"].done
        
        if current_focus_done:
            self.focus_points.pop(0)
        
        return True
    
    def find_nearest_element[P](self, elements: list[P], key: Callable[[P], tuple[int, int]] = None) -> P | None:
        """Find the nearest element from the npc in a list taking account of room(s) to traverse
        and raw distance.

        Returns:
            Nearest element (same type as the element inside the 'elements' list)
        """
        if len(elements) == 0: return None
        
        check_only_current_room: bool = False
        elements_found: list[tuple[P, tuple[int, int], list[str], float]] = []
        
        min_room_to_traverse: int = 9999
        
        for element in elements:
            position: tuple[int, int] = key(element) if key is not None else element
            
            # Check if element is in the same room. 
            # If so remove all found before if it is the first time and never
            # search outside of the room again
            if self.current_room["rect"].collidepoint(*position):
                
                if not check_only_current_room:
                    elements_found.clear()
                    check_only_current_room = True
                
                # Compute the distance between the character and the element 
                # (square distance used here since it is only used for comparisons)
                squared_dist = (position[0] - self.x) ** 2 + (position[1] - self.y) ** 2
                elements_found.append((element, position, [self.room_id], squared_dist))
                min_room_to_traverse = 1
            
            # Element is outside of the room
            elif not check_only_current_room:
                
                # Get the element room
                target_room: str = None
                for room_id, room in self.game.level_rooms[self.floor_id].items():
                    if room["rect"].collidepoint(position):
                        target_room = room_id
                        break
                    
                
                if target_room is None: continue
                
                # Find all the room to traverse
                
                path = find_all_paths(self.game.room_graph_links[self.floor_id], start=self.room_id, end=target_room)[0]
                
                # Remove already found elements when we found a path shorter than the others
                if len(path) < min_room_to_traverse:
                    elements_found.clear()
                
                # Add the element
                if len(path) <= min_room_to_traverse:
                    
                    # Find the leading door to the element
                    leading_door: Door = None
                    for door in self.game.level_rooms[self.floor_id][path[-1]]["doors"]:
                        if path[-2] in door.trigger_rects:
                            leading_door = door
                            break
                    
                    if leading_door is None: continue
                    
                    # Compute the distance between the leading door and the element 
                    # (square distance used here since it is only used for comparisons)
                    trigger_center = leading_door.trigger_rects[path[-1]].center
                    
                    squared_dist = (position[0] - trigger_center[0]) ** 2 + (position[1] - trigger_center[1]) ** 2
                    
                    elements_found.append((element, position, path, squared_dist))
                    min_room_to_traverse = len(path)
        
        # print([e for e in elements_found])
        # Get the element with the shortest dist   
        return min(elements_found, key=lambda e: e[3])[0]
        

    def pass_door(self, door: Door) -> None:
        
        self.vx = 0
        self.vy = 0
        
        current_room_trigger = door.trigger_rects[self.room_id]
        target_room_id = [rid for rid in door.trigger_rects.keys() if rid != self.room_id][0]
        target_room_trigger = door.trigger_rects[target_room_id]
        
        is_vertical: bool = door.rotation in [1, 3]
        
        if is_vertical:
            rotation = (door.rotation * 90 + (
                current_room_trigger.x < target_room_trigger.x
            ) * 180) % 360
        else:
            rotation = (door.rotation * 90 + (
                current_room_trigger.y < target_room_trigger.y
            ) * 180) % 360
        
        door.open_door()
        self.focus_position(
            target_position=current_room_trigger.center,
            target_rotation=rotation,
            number_frames=30,
            clear_queue=True
        )
        
        self.focus_position(
            target_position=target_room_trigger.center,
            target_rotation=rotation,
            number_frames=60
        )
        
        self.room_id = target_room_id
        
        self.current_pathfinding.clear()
        self.next_door = None
        
        
    def update(self) -> None:
        pass
        
    def get_room_collision_rects(self) -> Generator[pygame.Rect, None, None]:
        for wall_rect in self.current_room["walls"]:
            yield wall_rect
            
        for _, __, furniture_rect in self.current_room["furnitures"]:
            yield furniture_rect
            
    def go_to(self, position: tuple[int, int]) -> None:
        target_room: str = None
        
        for room_id, room in self.game.level_rooms[self.floor_id].items():
            if room["rect"].collidepoint(position):
                target_room = room_id
                break
        
        if target_room is None: return
        
        self.current_pathfinding.clear()
        
        self.room_to_traverse = [self.room_id]
        
        if self.room_id != target_room:
            self.room_to_traverse = find_all_paths(self.game.room_graph_links[self.floor_id], self.room_id, target_room)[0]
        
        self.target_room_position = position
        # print(self.room_to_traverse)
        
    def drag_body(self, other: "GameCharacter") -> None:
        if other.inconsious:
            
            def drag_npc() -> None:
                self.dragged_body = other
                
            self.game.scheduler.add(drag_npc, 30)
            self.focus_position(
                target_position=other.rect.center,
                target_rotation=(self.rotation + 20) % 360,
                number_frames=30
            )
            # self.busy_frame = 30
            # self.max_busy_frame = 30
            self.set_busy(30, illegal=True)
            
    def release_body(self) -> None:
        self.dragged_body = None
        self.doing_illegal_action = False
            
    def manage_pathfinding(self) -> None:
        
        if self.locked: return
        
        if self.inconsious: return
        
        # Follow the train CJ
        if self.current_pathfinding:
            # print(self, self.current_pathfinding)
            next_node_rect = self.current_pathfinding[0]
            
            dx = next_node_rect.centerx - self.x
            dy = next_node_rect.centery - self.y
            
            dist: float = math.sqrt(dx ** 2 + dy ** 2)
            
            speed = self.walk_speed
            if self.dragged_body is not None:
                speed = self.drag_speed
            
            # self.vx = dx / dist * speed
            # self.vy = dy / dist * speed
            
            desired_x = dx / dist * speed
            desired_y = dy / dist * speed
            
            steer_x = desired_x - self.vx
            steer_y = desired_y - self.vy
            
            steer_magnitude = math.sqrt(steer_x ** 2 + steer_y ** 2)
            
            max_steer = 0.08
            
            if steer_magnitude > max_steer:
                steer_x = (steer_x / steer_magnitude) * max_steer
                steer_y = (steer_y / steer_magnitude) * max_steer
                
            self.vx += steer_x
            self.vy += steer_y
            
            self.rotation = math.degrees(math.atan2(-self.vy, self.vx) - math.pi / 2)
            # print(self.rotation)
            
            if next_node_rect.collidepoint(self.x, self.y):
                self.current_pathfinding.pop(0)
            
                # Finished path
                if len(self.room_to_traverse) == 1 and not self.current_pathfinding:
                    self.room_to_traverse.clear()
                    self.current_pathfinding.clear()
                    self.next_door = None
                    self.target_room_position = None
                    self.is_waiting = True
                    self.vx = 0
                    self.vy = 0
                    if self.paths:
                        self.focus_position(
                            target_position=next_node_rect.center,
                            target_rotation=self.paths[0]["rotation"],
                            number_frames=30
                        )
 
        if self.next_door is not None and self.next_door.trigger_rects[self.room_id].collidepoint(self.x, self.y):
            self.room_to_traverse.pop(0)
            self.pass_door(self.next_door)
            
        # Create pathfinding between npc and next door or end 
        if not self.current_pathfinding and self.room_to_traverse and not self.focus_points:
            if len(self.room_to_traverse) > 1:
                next_room_id = self.room_to_traverse[1]
                for door in self.current_room["doors"]:
                    if next_room_id in door.trigger_rects:
                        self.next_door = door
                        break
                    
                self.create_pathfinding(
                    from_position=(self.x, self.y),
                    to_position=self.next_door.trigger_rects[self.room_id].center
                )
            elif len(self.room_to_traverse) == 1:
                self.create_pathfinding(
                    from_position=(self.x, self.y),
                    to_position=self.target_room_position
                )
            
    def stop_moving(self) -> None:
        self.vx = 0
        self.vy = 0
      
    def create_pathfinding(self, from_position: tuple[float, float], to_position: tuple[float, float]) -> None:
        start: tuple[int, int] = (
            int(from_position[0] / TILE_SIZE) - self.current_room["indexes"][0],
            int(from_position[1] / TILE_SIZE) - self.current_room["indexes"][1],
        )
        
        end: tuple[int, int] = (
            int(to_position[0] / TILE_SIZE) - self.current_room["indexes"][0],
            int(to_position[1] / TILE_SIZE) - self.current_room["indexes"][1],
        )
        
        # Check if in bound and accessible
        if (
            (
                not (0 <= start[0] < self.current_room["width"])
                or
                not (0 <= start[1] < self.current_room["height"])
                or
                not (0 <= end[0] < self.current_room["width"])
                or
                not (0 <= end[1] < self.current_room["height"])
            )
            and
            (
                self.current_room["pathfinding_grid"][start[0]][start[1]] == 0
                or
                self.current_room["pathfinding_grid"][end[0]][end[1]] == 0
            ) 
            
        ):
            return
        
        a_start_finder = AStarFinder(diagonal_movement=DiagonalMovement.only_when_no_obstacle)   
        grid = Grid(matrix=self.current_room["pathfinding_grid"])
        
        pathfinding_list, _ = a_start_finder.find_path(grid.node(*start), grid.node(*end), grid)
        pathfinding_list: list[GridNode]
        
        
        self.current_pathfinding.clear()
        
        node_size: int = int(TILE_SIZE / 5)
        
        for grid_node in pathfinding_list:
            node_position: tuple[float, float] = (
                (grid_node.x + self.current_room["indexes"][0]) * TILE_SIZE + TILE_SIZE / 2,
                (grid_node.y + self.current_room["indexes"][1]) * TILE_SIZE + TILE_SIZE / 2,
            )
            
            node_rect = pygame.Rect(
                node_position[0] - node_size / 2,
                node_position[1] - node_size / 2,
                node_size,
                node_size
            )
            
            self.current_pathfinding.append(node_rect)
            
        if len(self.current_pathfinding) > 1:
            self.current_pathfinding.pop(0)
            
        # print(self.current_pathfinding)
        
        # Remove unecessary path point so the player will move straight to main the objective if in sight
        if len(self.current_pathfinding) >= 3:
            cleaned_pathfinding: list[pygame.Rect] = []
            iteration = -1
            max_iteration = len(self.current_pathfinding) + 1
            try_i = 0
            
            while iteration != 0 and try_i < max_iteration:
                try_i += 1
                # print(random.random(), iteration, try_i)
                rect_start = self.rect if len(cleaned_pathfinding) == 0 else cleaned_pathfinding[-1]

                for i, path_rect in enumerate(self.current_pathfinding[::-1]):
                    collided: bool = False
                    for _, __, furniture_rect in self.current_room["furnitures"]:
                        # Furniture rectangle are inflated in the raycast check to avoid NPC being stuck for a few seconds
                        inflated_furniture_rect = furniture_rect.inflate(TILE_SIZE // 2, TILE_SIZE // 2)
                        
                        if (
                            self.segment_intersect_rect(*rect_start.topleft, *path_rect.topleft, rect=inflated_furniture_rect)
                            or
                            self.segment_intersect_rect(*rect_start.topright, *path_rect.topright, rect=inflated_furniture_rect)
                            or
                            self.segment_intersect_rect(*rect_start.bottomleft, *path_rect.bottomleft, rect=inflated_furniture_rect)
                            or
                            self.segment_intersect_rect(*rect_start.bottomright, *path_rect.bottomright, rect=inflated_furniture_rect)
                                                    
                        ): 
                            collided = True
                            break
                    
                    
                    if collided:
                        continue
                    else:
                        iteration = i
                        cleaned_pathfinding.append(path_rect)
                        break
                    
            if cleaned_pathfinding:
                self.current_pathfinding = cleaned_pathfinding
        
    def swap_disguise(self, other: "GameCharacter", **focus_position) -> None:
        # print("swap")
        
        def switch_npc_disguise() -> None:
            other.disguise, self.disguise = self.disguise, other.disguise
            
            other.udpate_inconsious_surf()
            self.udpate_inconsious_surf()
            
        self.game.scheduler.add(switch_npc_disguise, 60 * 2)
        # self.max_busy_frame = 60 * 3
        # self.busy_frame = 60 * 3
        self.set_busy(60 * 3, illegal=True)
        
        if focus_position:
            self.focus_position(**focus_position)
        else:
            self.focus_position(
                target_position=other.rect.center, 
                target_rotation=(other.rotation + 180) % 360, 
                number_frames=30
            )
        
    def can_see_point(self, point: tuple[float, float], player_see_through: bool = False, body_see_through: bool = False) -> bool:
        # Check if inside the same room
        if not self.current_room["rect"].collidepoint(point): return
        
        # Check character orientation
        dx = self.x - point[0]
        dy = self.y - point[1]
        
        squared_dist = dx ** 2 + dy ** 2
        
        if squared_dist == 0: return True
        
        npc_radian_angle = math.radians((self.rotation + 90) % 360)
        fx = math.cos(npc_radian_angle)
        fy = math.sin(npc_radian_angle)

        dist = math.sqrt(squared_dist)

        dir_x = dx / dist
        dir_y = -dy / dist

        dot_product = fx * dir_x + fy * dir_y

        if dot_product > -0.2: return False
        
        # Check walls intersection
        for wall_rect in self.current_room["walls"]:
            if self.segment_intersect_rect(self.x, self.y, point[0], point[1], rect=wall_rect): return False
            
        # Check all furniture intersection
        for furniture_data, _, rect in self.current_room["furnitures"]:
            if player_see_through and furniture_data.get("player_see_through", False): continue
            if body_see_through and furniture_data.get("body_see_through", False): continue
            
            if self.segment_intersect_rect(self.x, self.y, point[0], point[1], rect=rect): return False
            
        return True
        
            
    @staticmethod
    def segment_intersect_rect(x1: float, y1: float, x2: float, y2: float, rect: pygame.Rect) -> bool:
        if segments_intersect(x1, y1, x2, y2, *rect.topleft, *rect.topright): return True
        if segments_intersect(x1, y1, x2, y2, *rect.topright, *rect.bottomright): return True
        if segments_intersect(x1, y1, x2, y2, *rect.bottomright, *rect.bottomleft): return True
        if segments_intersect(x1, y1, x2, y2, *rect.bottomleft, *rect.topleft): return True
        
        return False
        
        
    def manage_body_dragged(self) -> None:
        if self.dragged_body is None: return
        
        self.dragged_body.x, self.dragged_body.y = self.rect.center
        self.dragged_body.accidental_death = False
        self.doing_illegal_action = True
        
    def get_killed(self) -> None:
        self.get_inconsious()
        self.alive = False
        
        if self.music_trigger is not None and self.is_target:
            self.game.play_music(self.music_trigger)
        
    def is_valid_place(self, point: tuple[int, int]) -> bool:
        room_to_check: Room = None
        for room in self.game.level_rooms.get(self.floor_id, {}).values():
            if room["rect"].collidepoint(*point):
                room_to_check = room
                break
            
        if room_to_check is None: return False
        
        for wall_rect in room["walls"]:
            if wall_rect.collidepoint(*point): return False
            
        for _, __, furniture_rect in room["furnitures"]:
            if furniture_rect.collidepoint(*point): return False
            
        return True
        
    def _scan_line_of_sight(self, player_see_through: bool = False, body_see_through: bool = False) -> None:
        start_pos_x = self.current_room["position"][0] + TILE_SIZE
        end_pos_x = self.current_room["position"][0] + self.current_room["pixel_width"] - TILE_SIZE
        
        start_pos_y = self.current_room["position"][1] + TILE_SIZE
        end_pos_y = self.current_room["position"][1] + self.current_room["pixel_height"] - TILE_SIZE
        
        self._line_of_sight_points_debug.clear()
        for x in range(start_pos_x, end_pos_x, 10):
            for y in range(start_pos_y, end_pos_y, 10):
                pos = (x, y)
                self._line_of_sight_points_debug.append((*pos, self.can_see_point(pos, player_see_through, body_see_through)))
        
    @property
    def current_room(self) -> Room:
        return self.game.level_rooms[self.floor_id][self.room_id]
    
    @property
    def current_indexes(self) -> list[int, int]:
        current_pos = self.rect.center
            
        x = current_pos[0] / TILE_SIZE
        y = current_pos[1] / TILE_SIZE
        
        if x < 0: x -= 1
        if y < 0: y -= 1

        return [int(x), int(y)]
 
 
class NPC(GameCharacter):
    
    all_npcs: list["NPC"] = []
    
    TIME_TO_LOSE_SIGHT: int = 3
    TIME_TO_RECHECK_TRESSPASS: int = 15
    
    def __init__(
                self, 
                game, 
                x, 
                y, 
                rotation, 
                disguise, 
                character, 
                room_id, 
                floor_id, 
                is_target=False, 
                check_trespass=False, 
                paths=None,
                music_trigger=None, 
                weapon=None
            ):
        super().__init__(
            game, 
            x, 
            y, 
            rotation, 
            disguise, 
            character, 
            room_id, 
            floor_id, 
            is_target, 
            check_trespass, 
            paths, 
            music_trigger, 
            weapon
        )
        
        self._current_state = NPCState.initial_loop
        
        self.all_npcs.append(self)
        
        self.compromise_infos: dict[str, CompromiseInfo] = {}
        self.trespass_infos: dict[str, TrespassInfo] = {}
        self.recoverable_score: int = 0
        
    def compromise_player(self, update_time: bool = True) -> None:
        if self.game.player.disguise["name"] not in self.compromise_infos:

            new_compromise_info: CompromiseInfo = {
                "disguise": self.game.player.disguise["name"],
                "time": time.time(),
                "position": self.game.player.rect.center,
                "room_id": self.game.player.room_id
            }
            
            self.compromise_infos[self.game.player.disguise["name"]] = new_compromise_info
            
        else:
            if update_time:
                self.compromise_infos[self.game.player.disguise["name"]]["time"] = time.time()

            self.compromise_infos[self.game.player.disguise["name"]]["position"] = self.game.player.rect.center
            self.compromise_infos[self.game.player.disguise["name"]]["room_id"] = self.game.player.room_id
            
        
    def share_compromise_infos(self, other: "NPC") -> None:
        compromise_disguises = set(self.compromise_infos).union(other.compromise_infos)
        
        shared_compromised_infos: dict[str, CompromiseInfo] = {}
        
        for disguise in compromise_disguises:
            npc_disguise_compromise_time = self.compromise_infos.get(disguise, {}).get("time", 0)
            other_disguise_compromise_time = self.compromise_infos.get(disguise, {}).get("time", 0)
            
            if npc_disguise_compromise_time >= other_disguise_compromise_time:
                shared_compromised_infos[disguise] = self.compromise_infos[disguise]
            else:
                shared_compromised_infos[disguise] = other.compromise_infos[disguise]
                
        self.compromise_infos = shared_compromised_infos.copy()
        other.compromise_infos = shared_compromised_infos.copy()
        
    def set_state(self, new_state: NPCState) -> None:
        self._current_state = new_state
        
    def pass_door(self, door) -> None:
        self.current_room["npcs"].remove(self)
        if self.dragged_body is not None:
            self.current_room["npcs"].remove(self.dragged_body)
            
        super().pass_door(door)
        self.current_room["npcs"].append(self)
        
        if self.dragged_body is not None:
            self.current_room["npcs"].append(self.dragged_body)
            
    def manage_npc_behaviour(self) -> bool:
        
        if self.locked: return False
        
        if self.inconsious: return False
            
        if not self.paths and self.original_path and not self.player_tracked:
            self.paths.extend(self.original_path)
            # print("loop_back")
        
        if not self.paths: return False
        
        if not self.is_waiting and self.paths and not self.current_pathfinding:
            self.go_to(position=self.paths[0]["position"])
            
        # Manage waiting
        if self.is_waiting and self.paths[0]["time"] != -1:
            self.wait_time += 1
            if self.wait_time >= self.paths[0]["time"]:
                self.paths.pop(0)
                # print("finish waiting", self.wait_time, self.paths)
                self.wait_time = 0
                self.is_waiting = False
                
                if self._current_state == NPCState.throwing_up:
                    self.set_state(NPCState.initial_loop)
                
        # Eat food
        if self.current_pathfinding and self.paths and (self.paths[0]["action_type"] == NPCActionType.food_interaction):
            
            food: Food = self.paths[0].get("metadata", {}).get("food", None)

            if food is not None and food.trigger_rect.collidepoint((self.x, self.y)):
                if (food.trigger_rect.x != food.rect.x):
                    rotation = -90 if (food.trigger_rect.x < food.rect.x) else 90
                else:
                    rotation = 180 if (food.trigger_rect.y < food.rect.y) else 0   
                    
                self.focus_position(food.trigger_rect.center, rotation, 30)
                self.bubble_popup_manager.popup(
                    source=food.surf,
                    duration=60 * 2
                )
                self.eat(food)
                
                self.current_pathfinding.clear()
                self.room_to_traverse.clear()
                self.target_room_position = None
                self.is_waiting = True
                    
        # Going to throw up
        if self._current_state == NPCState.going_for_throw_up and self.paths and self.paths[0]["action_type"] == NPCActionType.throw_up:
            throw_up_area: ThrowUpAreaData = self.paths[0].get("metadata", {}).get("throw_up", None)
            if throw_up_area is not None and throw_up_area["indexes"] == self.current_indexes:
                self.set_state(NPCState.throwing_up)
                self.focus_position(
                    target_position=(
                        throw_up_area["indexes"][0] * TILE_SIZE + int(TILE_SIZE / 2),
                        throw_up_area["indexes"][1] * TILE_SIZE + int(TILE_SIZE / 2)
                    ),
                    target_rotation=throw_up_area["rotation"] * 90,
                    number_frames=30
                )
                
                self.current_pathfinding.clear()
                self.room_to_traverse.clear()
                self.target_room_position = None
                self.is_waiting = True
                self.bubble_popup_manager.popup("*throwing up", self.paths[0]["time"])
                
        return True
        
    def eat(self, food: Food) -> None:
            
        if not food.poison: return
        
        # print(food.poison)
        
        poison_type = food.poison
        
        food.poison = 0
        
        def poison_npc() -> None:
            if poison_type == 1: # Sedative
                self.get_inconsious()
                self.sleeping = True
                self.stop_moving()
            elif poison_type == 2: # Emetic
                # TODO: Make character sick and search for a throw up area
                self.bubble_popup_manager.popup("I'm gonna\nthrow up !", 50 * 2, text_color=[0, 100, 0])
                self.seek_and_go_to_throw_up_area()
            elif poison_type == 3: # Lethal
                self.get_killed()
                self.alive = False
                self.accidental_death = True
                self.stop_moving()
                
        self.game.scheduler.add(poison_npc, 60 * 3)
        
    def seek_and_go_to_throw_up_area(self) -> None:
        
        all_floor_throw_up: list[ThrowUpAreaData] = get_from_dict(self.game.level_data, ["throw_up", self.floor_id], [])
        used_throw_up_areas = self.get_all_used_throw_up_areas()
        
        nearset_throw_up_area = self.find_nearest_element(
            [t for t in all_floor_throw_up if t not in used_throw_up_areas], 
            lambda t: (t["indexes"][0] * TILE_SIZE, t["indexes"][1] * TILE_SIZE)
        )
        
        if nearset_throw_up_area is None:
            self.bubble_popup_manager.popup("Ok nevermind it will be fine...", 60 * 2)
            return
        
        # self._current_state = NPCState.going_for_throw_up
        self.set_state(NPCState.going_for_throw_up)
        # self.paths.clear()
        self.interrupt_pathfinding()
        self.paths.append({
            "action_type": NPCActionType.throw_up,
            "metadata": {"throw_up": nearset_throw_up_area},
            "rotation": nearset_throw_up_area["rotation"],
            "position": (
                nearset_throw_up_area["indexes"][0] * TILE_SIZE + int(TILE_SIZE / 2), 
                nearset_throw_up_area["indexes"][1] * TILE_SIZE + int(TILE_SIZE / 2)
            ),
            "time": 60 * 60
        })
        
        # self.interrupt_pathfinding()
        
    def interrupt_pathfinding(self) -> None:
        # print(self, "interrupt")
        self.room_to_traverse.clear()
        self.current_pathfinding.clear()
        self.paths.clear()
        self.next_door = None
        self.target_room_position = None
        self.is_waiting = False
        for metadata_key in ["food", "throw_up"]:
            if self.metadata.get(metadata_key, None) is not None:
                del self.metadata[metadata_key]
                
        self.vx, self.vy = 0, 0
                
    def manage_spot_player_actions(self) -> None:
        self.just_spotted_player_short_term = False
        self.just_spotted_player_long_term = False
        self.player_tracked = False
        if self.inconsious: return
        
        # NPC still track player for a couple of seconds even if not insight
        current_compromise_info = self.compromise_infos.get(self.game.player.disguise["name"], None)
        
        if (
            current_compromise_info is not None 
            and time.time() - current_compromise_info.get("time", 0) < self.TIME_TO_LOSE_SIGHT
        ):
            self.compromise_player(update_time=False)
            self.player_tracked = True
            
        if self.game.player.room_id != self.room_id: return
        
        # Compromise player when doing an illegal action or wearing compromised disguise if insight
        if (
            (
                self.game.player.doing_illegal_action
                or self.game.player.disguise["name"] in self.compromise_infos
            )
            and self.can_see_point(
                self.game.player.rect.center, 
                player_see_through=True
            )
        ):  
            current_compromise_info = self.compromise_infos.get(self.game.player.disguise["name"], None)
            
            if (
                current_compromise_info is None
                or ((time.time() - current_compromise_info["time"]) > 10)
            ):
                self.just_spotted_player_long_term = True
                
                if current_compromise_info is None:
                    rating_event = self.game.rating_system.event_trigger(EventName.illegal_action)
                    if self.is_target and rating_event is not None:
                        self.recoverable_score += rating_event["score"]
                
            self.compromise_player()
            
            if not self.player_tracked:
                self.just_spotted_player_short_term = True
            
            self.player_tracked = True
            
    def manage_spot_body_found(self) -> None:
        self.just_spotted_body_found = None
        if self.inconsious: return
        
        for npc in self.current_room["npcs"]:
            if (
                npc.inconsious 
                and self not in npc.metadata.get("found_by", set())
                and self.can_see_point(npc.rect.center, player_see_through=False, body_see_through=False)
            ):
                if npc.metadata.get("found_by", None) is None:
                    npc.metadata["found_by"] = set()
                    
                self.just_spotted_body_found = npc
                
                if not self.accidental_death and len(npc.metadata["found_by"]) == 0:
                    rating_event = self.game.rating_system.event_trigger(EventName.body_found)
                    if self.is_target and rating_event is not None:
                        self.recoverable_score += rating_event["score"]
                    
                npc.metadata["found_by"].add(self)
                break
            
    def manage_spot_trespassing(self) -> None:
        self.just_spotted_trespass = False
        if self.inconsious: return
        if not self.check_trespass: return
        
        if (
            self.game.player.is_trespassing()
            and (
                    self.game.player.disguise["name"] not in self.trespass_infos
                    or (
                        self.game.player.disguise["name"] in self.trespass_infos
                        and (time.time() - self.trespass_infos[self.game.player.disguise["name"]]["time"]) > self.TIME_TO_RECHECK_TRESSPASS
                    )
                )
            and self.can_see_point(
                self.game.player.rect.center,
                player_see_through=True,
                body_see_through=True
            )
            ):
            if self.trespass_infos.get(self.game.player.disguise["name"], None) is None:
                self.trespass_infos[self.game.player.disguise["name"]] = {
                    "count": 1,
                    "disguise": self.game.player.disguise["name"],
                    "room_id": self.game.player.room_id,
                    "time": time.time()
                }
            else:
                self.trespass_infos[self.game.player.disguise["name"]]["count"] += 1
                self.trespass_infos[self.game.player.disguise["name"]]["time"] = time.time()
                
            rating_event = self.game.rating_system.event_trigger(EventName.trespassing)
            if self.is_target and rating_event is not None:
                self.recoverable_score += rating_event["score"]
                
            self.just_spotted_trespass = True
            
    def get_killed(self):
        super().get_killed()
        
        if not self.is_target:
            self.game.rating_system.event_trigger(EventName.innocent_kill)
            
        if self.is_target:
            self.game.rating_system.update_score_by_amount(-self.recoverable_score)
            
    def draw(self) -> None:
        super().draw()
        
        if self.inconsious: return
        
        if self.game.player.disguise["name"] in self.compromise_infos:
            pygame.draw.circle(
                self.game.window,
                color="orange" if self.player_tracked else "white",
                center=self.game.camera.convert_pos((self.rect.centerx, self.rect.top - 15)),
                radius=5
            )
            
        if self.is_target:
            pygame.draw.circle(
                self.game.window,
                color="red",
                center=self.game.camera.convert_pos((self.rect.centerx, self.rect.top - 15)),
                radius=5,
                width=2
            )
    
    def update(self):
        self.manage_spot_player_actions()
        self.manage_spot_body_found()
        self.manage_spot_trespassing()
        self.manage_npc_behaviour()
        self.manage_pathfinding()
        self.manage_body_dragged()
        self.manage_movement()
        self.bubble_popup_manager.update()
        
    
    @classmethod        
    def get_all_used_throw_up_areas(cls) -> list[ThrowUpAreaData]:
        used_throw_up_areas: list[ThrowUpAreaData] = []
        for npc in cls.all_npcs:
            if npc.paths and npc.paths[0]["action_type"] == NPCActionType.throw_up:
                throw_up_area: ThrowUpAreaData | None = npc.paths[0].get("metadata", {}).get("throw_up", None)
                if throw_up_area is not None:
                    used_throw_up_areas.append(throw_up_area)
                    
        return used_throw_up_areas
    

class Civilian(NPC):
    def manage_npc_behaviour(self) -> bool:
        
        if not super().manage_npc_behaviour(): return False 
        
        if self.just_spotted_player_short_term:
            self.bubble_popup_manager.popup("!", 30, text_color="red")
            
        if self.just_spotted_player_long_term:
            self.bubble_popup_manager.popup("Someone help please !!", 60 * 2, text_color="red")
            
        return True
    
    def manage_spot_body_found(self) -> None:
        super().manage_spot_body_found()
        
        if self.just_spotted_body_found is not None:
            self.bubble_popup_manager.popup(self.just_spotted_body_found.inconsious_surf, duration=60 * 3)
            self.bubble_popup_manager.popup("I just found someone on the floor!", duration=60 * 3)
            
    def manage_spot_trespassing(self) -> None:
        super().manage_spot_trespassing()
        
        if self.just_spotted_trespass:
            self.bubble_popup_manager.popup("Excuse me? You are not supposed to be there...", duration=60 * 3)



class Guard(NPC):
    
    MIN_DIST_AGGRO_PLAYER = 30
    MAX_DIST_AGGRO_PLAYER = 100
    
    def __init__(
        self, 
        game, 
        x, 
        y, 
        rotation, 
        disguise, 
        character, 
        room_id, 
        floor_id, 
        is_target=False, 
        check_trespass=False, 
        paths=None,
        music_trigger=None,
        weapon=None
    ):
        super().__init__(
            game, 
            x, 
            y, 
            rotation, 
            disguise, 
            character, 
            room_id, 
            floor_id, 
            is_target, 
            check_trespass, 
            paths,
            music_trigger,
            weapon
        )
        
        self.check_trespass = True
    
    def manage_npc_behaviour(self) -> bool:
        
        if not super().manage_npc_behaviour(): return False
        
        if self.just_spotted_player_short_term:
            self.bubble_popup_manager.popup("!", 30, text_color="red")
            self.interrupt_pathfinding()
            
        if self.just_spotted_player_long_term:
            self.bubble_popup_manager.popup("Hey what are you doing?!", 60 * 2, text_color="red")
            if self.game.current_track_playing not in MUSIC_PARAMS["hostile_musics"]:
                self.game.play_music(random.choice(list(MUSIC_PARAMS["hostile_musics"])))
            
        if self.player_tracked and not self.paths:
            for _ in range(10):
                # Get random position around the player
                player_position = self.game.player.rect.center
                random_angle = math.radians(random.randint(0, 360))
                
                random_distance = (
                    self.MIN_DIST_AGGRO_PLAYER
                    + (self.MAX_DIST_AGGRO_PLAYER - self.MIN_DIST_AGGRO_PLAYER) * random.random()
                )
                
                dx = math.cos(random_angle) * random_distance
                dy = math.sin(random_angle) * random_distance
                
                new_position = int(player_position[0] + dx), int(player_position[1] + dy)
                 
                if self.is_valid_place(new_position):
                    self.paths.append({
                        "action_type": NPCActionType.wait,
                        "metadata": {},
                        "position": new_position,
                        "rotation": 0,
                        "time": 60 * random.randint(1, 3)
                    })
                    break
             
        return True
    
    def manage_rotation(self) -> None:
        if self.player_tracked:
            player_pos = self.game.player.rect.center
            npc_pos = self.rect.center
            
            dx = player_pos[0] - npc_pos[0]
            dy = player_pos[1] - npc_pos[1]
            
            self.rotation = (math.degrees(math.atan2(-dy, dx))) - 90 % 360
            
    def manage_spot_body_found(self):
        super().manage_spot_body_found()
        
        if self.just_spotted_body_found is not None:
            self.bubble_popup_manager.popup(self.just_spotted_body_found.inconsious_surf, duration=60)
            self.bubble_popup_manager.popup("Hey are you ok?", duration=60)
            
    def manage_spot_trespassing(self) -> None:
        super().manage_spot_trespassing()
        
        if self.just_spotted_trespass:
            self.bubble_popup_manager.popup("Hey!\nYou got no business here!\nGet lost!", duration=60 * 3)
        
    def update(self):
        super().update()
        self.manage_rotation()
    
    
        
class Player(GameCharacter):
    
    MAX_NPC_INTERACTION_DISTANCE: float = 40
    MIN_NPC_INTERACTION_DISTANCE: float = 10

    def __init__(self, game, x, y, rotation, disguise, character, room_id, floor_id, is_target = False, check_trespass=False, paths=None, music_trigger=None, weapon=None):
        super().__init__(game, x, y, rotation, disguise, character, room_id, floor_id, is_target, check_trespass, paths, music_trigger, weapon)
        
        self.available_actions: AvailableActions = {}
        self.action_menu_index: int = None
        
        
    def manage_available_actions(self) -> None:
        
        current_selected_action: str | None = None        
        if self.available_actions and self.action_menu_index is not None:
            action_list = list(self.available_actions)
            
            current_selected_action = action_list[self.action_menu_index]
        
        self.available_actions.clear()
        
        if self.busy_frame: return
        
        # Check if player is close to a door
        for door in self.current_room["doors"]:
            if door.trigger_rects[self.room_id].collidepoint((self.x, self.y)):
                self.available_actions["pass_door"] = door
                break
            
        # Check if player is inside a food trigger
        for food in self.current_room["foods"]:
            if not food.poisonned and food.trigger_rect.collidepoint((self.x, self.y)):
                # TODO: Check player inventory for poisons
                self.available_actions["lethal_poison_food"] = (food, 3)
                self.available_actions["emetic_poison_food"] = (food, 2)
                self.available_actions["sedate_poison_food"] = (food, 1)
                break
        
        nearest_container: Container | None = None
        for container in self.current_room["containers"]:     
            if container.trigger_rect.colliderect(self.rect):
                nearest_container = container
                break
        
        # Player is dragging a body     
        if self.dragged_body is not None:
            
            # Hide body
            if nearest_container is not None and not nearest_container.full:
                self.available_actions["hide_body"] = (nearest_container, self.dragged_body)
            
            # Release body
            self.available_actions["release_body"] = self.dragged_body
        else:
            if nearest_container is not None and nearest_container.bodies:
                for body in nearest_container.bodies:
                    self.available_actions[f"container_swap_disguise_{body.disguise['name']}"] = (nearest_container, body)
        
        for npc in self.current_room["npcs"]:
            
            if npc.inconsious:
                if self.dragged_body is None and npc.rect.colliderect(self.rect):
                    self.available_actions["drag_body"] = npc
                    self.available_actions["swap_disguise"] = npc
                # elif self.dragged_body is not None:
                #     self.available_actions["release_body"] = self.dragged_body      
            else:
                dx = self.x - npc.x 
                dy = self.y - npc.y
                squared_dist = (dx ** 2 + dy ** 2)
                # Check if player is right behind a NPC
                if (
                    squared_dist != 0
                    and (squared_dist <= self.MAX_NPC_INTERACTION_DISTANCE ** 2) # Player is close enough to the npc
                ): 
                    npc_radian_angle = math.radians((npc.rotation + 90) % 360)
                    fx = math.cos(npc_radian_angle)
                    fy = math.sin(npc_radian_angle)
                    
                    dist = math.sqrt(squared_dist)
                    
                    dir_x = dx / dist
                    dir_y = -dy / dist
                    
                    dot_product = fx * dir_x + fy * dir_y
                    
                    if dot_product <= -0.5:
                        self.available_actions["fiber_wire_npc"] = npc
                        self.available_actions["knock_out_npc"] = npc
                        self.available_actions["sedate_npc"] = npc # TODO: Check inventory
                        break
                    
        # Exit level
        if self.game.has_killed_all_targets:
            for exit_area in self.game.exit_areas[self.floor_id]:
                if exit_area["rect"].collidepoint(self.rect.center):
                    self.available_actions["exit_level"] = exit_area
                    break
        
        if current_selected_action in self.available_actions:
            self.action_menu_index = list(self.available_actions).index(current_selected_action)
        elif self.action_menu_index is None and self.available_actions:
            self.action_menu_index = 0
        else:
            self.action_menu_index = None
        
    def manage_controls(self, all_events: list[pygame.Event]) -> None:
        
        
        if self.busy_frame > 0: return
        
        if self.current_pathfinding: return

        if self.door_transition or self.focus_points: return
        
        key_pressed = pygame.key.get_pressed()
        
        # if key_pressed[pygame.K_LEFT]:
        #     self.rotation = (self.rotation + 6) % 360
        # if key_pressed[pygame.K_RIGHT]:
        #     self.rotation = (self.rotation - 6) % 360
        
        self.manage_rotation()
            
        scroll_y: int = 0
        
        for event in all_events:
            if event.type == pygame.MOUSEWHEEL:
                scroll_y = event.y
                
        if scroll_y and self.action_menu_index is not None and self.available_actions:
            self.action_menu_index = (self.action_menu_index - scroll_y) % len(self.available_actions)
        
        speed: float = self.run_speed if key_pressed[pygame.K_LSHIFT] else self.walk_speed
        
        if self.dragged_body is not None:
            speed = self.drag_speed
        
        self.vx = 0
        self.vy = 0
        
        if key_pressed[pygame.K_q]:
            self.vx = -speed
        elif key_pressed[pygame.K_d]:
            self.vx = speed
                    
        if key_pressed[pygame.K_z]:
            self.vy = -speed
        elif key_pressed[pygame.K_s]:
            self.vy = speed            

        if not (self.vx == 0 and self.vy == 0):
            magnitude = math.sqrt(self.vx ** 2 + self.vy ** 2)

            self.vx = self.vx / magnitude * speed
            self.vy = self.vy / magnitude * speed
        
        # Pressing Space will attempt to execute the current selected action in the topleft menu
        if pygame.key.get_just_released()[pygame.K_SPACE]:
            self.execute_selected_action()
            
        # if pygame.key.get_just_released()[pygame.K_l]:
        if key_pressed[pygame.K_l]:
            self._scan_line_of_sight(player_see_through=False, body_see_through=False)
            
        if pygame.key.get_just_released()[pygame.K_c]:
            self._line_of_sight_points_debug.clear()
            
    def manage_rotation(self) -> None:
        mouse_pos = pygame.mouse.get_pos()
        
        dx = self.game.window.get_width() / 2 - mouse_pos[0]
        dy = self.game.window.get_height() / 2 - mouse_pos[1]
        
        self.rotation = (int(math.degrees(math.atan2(-dy, dx))) + 90) % 360
    
    def execute_selected_action(self) -> None:
        if (not self.available_actions or self.action_menu_index is None): return
        
        current_action_key = list(self.available_actions)[self.action_menu_index]
        # print(current_action_key)
        # Pass throug the door and change room
        if current_action_key == "pass_door":
            door = self.available_actions.get("pass_door", None)
            if door is not None:
                self.pass_door(door)
                return
        
        if current_action_key == "sedate_npc":
            return self.pacify(npc=self.available_actions["sedate_npc"], pacification_type=0, pacification_time=60 * 5)
                
        if current_action_key == "knock_out_npc":
            return self.pacify(npc=self.available_actions["knock_out_npc"], pacification_type=1, pacification_time=60 * 5)
        
        if current_action_key == "fiber_wire_npc":
            return self.pacify(npc=self.available_actions["fiber_wire_npc"], pacification_type=2, pacification_time=60 * 2)
        
        if current_action_key == "swap_disguise":
            return self.swap_disguise(self.available_actions["swap_disguise"])
            
        if current_action_key == "drag_body":
            return self.drag_body(self.available_actions["drag_body"])
        
        if current_action_key == "release_body":
            return self.release_body()
        
        if current_action_key in {"lethal_poison_food", "emetic_poison_food", "sedate_poison_food"}:
            food, poison_type = self.available_actions[current_action_key]
            return self.poison_food(food, poison_type)
        
        if current_action_key == "hide_body":
            container, body = self.available_actions["hide_body"]
            self.hide_body(body, container)
        
        if current_action_key.startswith("container_swap_disguise_"):
            container: Container
            body: NPC
            container, body = self.available_actions[current_action_key]
            self.swap_disguise(
                body, 
                target_position=container.trigger_rect.center,
                target_rotation=container.player_rotation,
                number_frames=30
            )
        
        if current_action_key == "exit_level":
            self.exit_level()
            
    def exit_level(self) -> None:
        sys.exit()
        
    def hide_body(self, body: NPC, container: Container) -> None:
        
        hide_time: int = 60 * 2
        
        self.release_body()
        
        self.focus_position(
            target_position=container.trigger_rect.center,
            target_rotation=container.player_rotation,
            number_frames=hide_time
        )
        
        body.focus_position(
            target_position=container.main_rect.center,
            target_rotation=container.player_rotation + 90,
            number_frames=hide_time
        )
        
        # self.max_busy_frame = hide_time
        # self.busy_frame = hide_time
        self.set_busy(hide_time, illegal=True)
        
        container.bodies.append(body)
        
        def npc_hidden() -> None:
            body.hidden = True
            self.game.rating_system.event_trigger(EventName.body_hidden)
        
        self.game.scheduler.add(task=npc_hidden, schedule=hide_time)
        
        
    def poison_food(self, food: Food, poison_type: int) -> None:
        """Apply poison on food

        Args:
            food (Food): Food object to poison
            poison_type (int): 1: Sedative
                               2: Emetic
                               3: Lethal
        """
        if (food.trigger_rect.x != food.rect.x):
            rotation = -90 if (food.trigger_rect.x < food.rect.x) else 90
        else:
            rotation = 180 if (food.trigger_rect.y < food.rect.y) else 0   
            
        self.focus_position(food.trigger_rect.center, rotation, 30)
        
        # self.max_busy_frame = 60 * 2
        # self.busy_frame = self.max_busy_frame
        self.set_busy(
            60 * 2, 
            illegal=self.disguise["name"] not in self.game.ALLLOWED_POISON_DIGUISES
        )
        # print(self.disguise["name"], self.game.ALLLOWED_POISON_DIGUISES)
        
        def apply_poison() -> None:
            food.poison = poison_type
            
        self.game.scheduler.add(apply_poison, self.max_busy_frame)
        
            
    def pacify(self, npc: "NPC", pacification_type: int, pacification_time: int) -> None:
        """Pacify any npc

        Args:
            npc (NPC): NPC to pacify
            pacification_type (int): Type of pacification ->  0: Sedate; 1: Knock out;  2: Kill;
            pacification_time (int): Time it take to pacify the npc
        """
        npc_radian_angle = math.radians((npc.rotation + 90) % 360)
        fx = math.cos(npc_radian_angle)
        fy = -math.sin(npc_radian_angle)
        
        self.focus_position(
            target_position=(npc.x - 15 * fx, npc.y - 15 * fy), 
            target_rotation=npc.rotation, 
            number_frames=20
        )
        npc.locked = True
        npc.vx = 0
        npc.vy = 0
        # self.max_busy_frame = pacification_time
        # self.busy_frame = self.max_busy_frame
        self.set_busy(pacification_time, illegal=True)
        
        def incousious_npc() -> None:
            npc.get_inconsious()
            
            if pacification_type == 0: # Sedate
                npc.sleeping = True
            elif pacification_type == 1: # Knock out
                npc.sleeping == False
            elif pacification_type == 2: # Kill
                npc.get_killed()
                
            if pacification_type != 2 and not npc.is_target:
                self.game.rating_system.event_trigger(EventName.pacification)
                
            npc.locked = False
        
        self.game.scheduler.add(task=incousious_npc, schedule=pacification_time)
        
        npc.bubble_popup_manager.clear()
        
    def update(self, all_events: list[pygame.Event]):
        self.bubble_popup_manager.update()
        self.manage_available_actions()
        self.manage_body_dragged()
        self.manage_controls(all_events=all_events)
        self.manage_pathfinding()
        self.manage_busy()
        self.manage_movement()

        
    def manage_busy(self) -> None:
        self.busy_frame = max(0, self.busy_frame - 1)
        
        if self.busy_frame == 0 and self.max_busy_frame:
            self.max_busy_frame = 0
            self.doing_illegal_action = False
            
    def pass_door(self, door):
        
        if self.dragged_body is not None:
            self.current_room["npcs"].remove(self.dragged_body)
        super().pass_door(door)
        
        if self.dragged_body is not None:
            self.current_room["npcs"].append(self.dragged_body)
            
        if (
            self.current_room["music_trigger"] is not None 
            and self.current_room["music_trigger"] not in self.game.room_music_played
        ):
            self.game.play_music(self.current_room["music_trigger"])
            self.game.room_music_played.add(self.current_room["music_trigger"])
        
            
    def draw(self) -> None:
        super().draw()

        if self.busy_frame:
            rect_width: int = 70
            rect_height: int = 10
            rect_x = self.rect.centerx - rect_width / 2
            pygame.draw.rect(
                self.game.window,
                "lightgray",
                (
                    *self.game.camera.convert_pos((rect_x,
                    self.rect.top - rect_height - 10)),
                    rect_width,
                    rect_height
                )
            )
            
            pygame.draw.rect(
                self.game.window,
                "red",
                (
                    *self.game.camera.convert_pos((rect_x,
                    self.rect.top - rect_height - 10)),
                    int(rect_width * (1 - self.busy_frame / self.max_busy_frame)),
                    rect_height
                )
            )
        
        # Test line of sight mechanic
        # mouse_pos = pygame.mouse.get_pos()
        # mouse_pos_game = self.game.camera.reverse_pos(mouse_pos)
        
        # pygame.draw.line(
        #     self.game.window, 
        #     "green" if self.can_see_point(mouse_pos_game) else "red",
        #     start_pos=self.game.camera.convert_pos((self.x, self.y)),
        #     end_pos=mouse_pos,
        # )
        
        for x, y, can_see in self._line_of_sight_points_debug:
            pygame.draw.circle(
                self.game.window,
                "green" if can_see else "red",
                self.game.camera.convert_pos((x, y)),
                2
            )
            
    def is_trespassing(self) -> bool:
        return self.disguise["name"] not in self.current_room["allowed_disguises"]
    

    
class NPCState(int, Enum):
    initial_loop = 0
    going_for_a_body = 1
    hostile_to_player = 2
    heard_a_sound = 3
    investigating_sound = 4
    search_area = 5
    follow_trespassing_player = 6
    escort_mode_out = 7
    npc_talking = 8
    going_for_throw_up = 9
    throwing_up = 10