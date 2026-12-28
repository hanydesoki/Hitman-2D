import os
import json
import random
import time

import pygame

from .utilities import (
    load_assets, 
    get_from_dict,
    set_to_dict,
    find_all_element_from_type,
    generate_unique_id
)

from .settings import *
from .camera import Camera
from .npc import NPC, Player, Guard, Civilian, DisguiseData, CharacterData
from .door import Door, DoorSurfaces
from .food import Food
from .container import Container
from .scheduler import Scheduler
from .rating_system import RatingSystem
from .jukebox import JukeBox


class Room(TypedDict):
    room_id: str
    indexes: list[int, int]
    wall_tile: str
    floor_tile: str
    floor: int
    width: int
    height: int
    position: list[int, int]
    pixel_width: int
    pixel_height: int
    surface: pygame.Surface
    walls: list[pygame.Rect]
    furnitures: list[tuple[FurnitureData, pygame.Surface, pygame.Rect]]
    npcs: list[NPC]
    doors: list[Door]
    containers: list[Container]
    rect: pygame.Rect
    pathfinding_grid: list[list[int]]
    allowed_disguises: set[str]
    foods: list[Food]
    music_trigger: str | None


class ExitArea(TypedDict):
    exit_data: ExitData
    rect: pygame.Rect


class Game:
    
    TRACK_FOLDER = "Tracks"
    
    ALLLOWED_POISON_DIGUISES: set[str] = {
        "Kitchen"
    }
    
    def __init__(self, level_path: str, asset_path: str):
        pygame.init()
        
        self.window: pygame.Surface = pygame.display.set_mode(SCREEN_SIZE)
        
        self.level_path: str = level_path
        self.asset_path: str = asset_path
        
        self.level_rooms: dict[str, dict[str, Room]] = {}
        self.room_graph_links: dict[str, dict[str, list[str]]] = {}
        
        self.doors: dict[str, list[Door]] = {}
                
        if os.path.exists(level_path):
            with open(level_path, "r") as f:
                self.level_data: LevelData = json.load(f)
        else:
            raise FileExistsError("Level not exists.")
        
        self.assets: dict = load_assets(asset_path)
        
        self.player: Player = None
        self.has_killed_all_targets: bool = False
        self.exit_areas: dict[str, list[ExitArea]] = {}
        self.exit_icon: pygame.Surface = self.assets["Icons"]["exit"]
        self.exit_icon.set_colorkey("black")
        self.exit_icon.set_alpha(100)
        
        self.initial_setup()
        
        self.scheduler = Scheduler()
        
        self.run_loop: bool = True
        self.clock: pygame.Clock = pygame.Clock()
        
        self.camera: Camera = Camera()
        
        self.current_floor: str = "0"
        
        self.rating_system = RatingSystem(self)
        
        self.jukebox = JukeBox()
        
        self.room_music_played: set[str] = set()
        
        # self.play_music("Vegas.ogg")
        
        self.fonts: dict[str, pygame.Font] = {
            "player_actions": pygame.font.SysFont("Arial", 25),
        }
        
    def initial_setup(self) -> None:
        
        level_foods: dict[str, list[Food]] = {}
        self.exit_areas.clear()
        
        for floor_level, floor_data in self.level_data["rooms"].items():
            self.doors[floor_level] = []
            self.level_rooms[floor_level] = {}
            self.room_graph_links[floor_level] = {}
            
            all_furnitures: list[FurnitureData] = get_from_dict(self.level_data, ["furnitures", floor_level], [])[:]
            all_npcs: list[NPCData] = get_from_dict(self.level_data, ["npc", floor_level], [])[:]
            all_doors: list[DoorData] = get_from_dict(self.level_data, ["doors", floor_level], [])[:]
            all_foods: list[FoodData] = get_from_dict(self.level_data, ["food", floor_level], [])[:]
            all_exits: list[ExitData] = get_from_dict(self.level_data, ["exit", floor_level], [])
            
            self.exit_areas[floor_level] = []
            for exit_data in all_exits:
                exit_rect = pygame.rect.Rect(
                    exit_data["indexes"][0] * TILE_SIZE,
                    exit_data["indexes"][1] * TILE_SIZE,
                    exit_data["width"] * TILE_SIZE,
                    exit_data["height"] * TILE_SIZE
                )
                
                self.exit_areas[floor_level].append({
                    "exit_data": exit_data,
                    "rect": exit_rect
                })
                
            
            floor_foods: list[Food] = []
            level_foods[floor_level] = floor_foods
            
            for room_id, room_data in floor_data.items():
                
                room_furnitures: list[tuple[FurnitureData, pygame.Surface, pygame.Rect]] = []
                # room_npcs: list[NPC] = []
                room_walls: list[pygame.Rect] = []
                room_foods: list[Food] = []
                room_containers: list[Container] = []
                
                # Room Surface
                pixel_width: int = room_data["width"] * TILE_SIZE
                pixel_height: int = room_data["height"] * TILE_SIZE
                
                pathfinding_grid: list[list[int]] = [[1 for _ in range(room_data["width"])] for __ in range(room_data["height"])]
                
                room_position: tuple[int, int] = (room_data["indexes"][0] * TILE_SIZE, room_data["indexes"][1] * TILE_SIZE)
                
                room_surface = pygame.Surface((pixel_width, pixel_height))
                
                wall_surf: pygame.Surface = get_from_dict(self.assets, room_data["wall_tile"].split(os.path.sep), None)
                floor_surf1: pygame.Surface = get_from_dict(self.assets, [*room_data["floor_tile"].split(os.path.sep), "0"], None)
                floor_surf2: pygame.Surface = get_from_dict(self.assets, [*room_data["floor_tile"].split(os.path.sep), "1"], floor_surf1)
                
                # Create room wall collision rects
                top_wall_rect = pygame.Rect(
                    room_position[0],
                    room_position[1],
                    room_data["width"] * TILE_SIZE,
                    TILE_SIZE,
                )
                
                left_wall_rect = pygame.Rect(
                    room_position[0],
                    room_position[1],
                    TILE_SIZE,
                    pixel_height
                )
                
                bottom_wall_rect = pygame.Rect(
                    room_position[0],
                    room_position[1] + (room_data["height"] - 1) * TILE_SIZE,
                    pixel_width,
                    TILE_SIZE
                )
                
                right_wall_rect = pygame.Rect(
                    room_position[0] + (room_data["width"] - 1) * TILE_SIZE,
                    room_position[1],
                    TILE_SIZE,
                    pixel_height
                )
                
                room_walls.extend((top_wall_rect, left_wall_rect, bottom_wall_rect, right_wall_rect))
                
                for i in range(room_data["width"]):
                    for j in range(room_data["height"]):
                        is_wall: bool = (i in [0, room_data["width"] - 1]) or (j in [0, room_data["height"] - 1])
                          
                        if is_wall:
                            pathfinding_grid[j][i] = 0
                            
                        
                        tile_surf: pygame.Surface = wall_surf if is_wall else (floor_surf1 if (i + j) % 2 else floor_surf2)
                        
                        room_surface.blit(tile_surf, (i * TILE_SIZE, j * TILE_SIZE))
                        
                # Place furnitures
                for furniture in all_furnitures[:]:
                    if (
                        (room_data["indexes"][0] <= furniture["indexes"][0] <= room_data["indexes"][0] + room_data["width"])
                        and  
                        (room_data["indexes"][1] <= furniture["indexes"][1] <= room_data["indexes"][1] + room_data["height"])
                    ):  
                        
                        furniture_position: list[int, int] = (furniture["indexes"][0] * TILE_SIZE, furniture["indexes"][1] * TILE_SIZE)
                        
                        furniture_surf: pygame.Surface = pygame.transform.rotate(
                            get_from_dict(self.assets, furniture["asset"].split(os.path.sep), None), 
                            furniture["rotation"] * 90
                        )
                        
                        furniture_surf.set_colorkey("black")
                        
                        furniture_rect = furniture_surf.get_rect(topleft=furniture_position)

                        room_furnitures.append((furniture, furniture_surf, furniture_rect))
                        
                        relative_furniture_position: tuple[int, int] = (
                            furniture_position[0] - room_position[0], 
                            furniture_position[1] - room_position[1]
                        )
                        
                        room_surface.blit(furniture_surf, relative_furniture_position)
                        
                        # Place a container object if it is one
                        if furniture["asset"].split(os.path.sep)[-2] == "Containers":
                            container_main_rect = furniture_rect.copy()
                            if furniture["rotation"] == 0:
                                container_trigger_rect = pygame.Rect(furniture_rect.left, furniture_rect.bottom, furniture_rect.width, TILE_SIZE)
                            elif furniture["rotation"] == 2:
                                container_trigger_rect = pygame.Rect(furniture_rect.left, furniture_rect.top - TILE_SIZE, furniture_rect.width, TILE_SIZE)
                            elif furniture["rotation"] == 3:
                                container_trigger_rect = pygame.Rect(furniture_rect.left - TILE_SIZE, furniture_rect.top, TILE_SIZE, furniture_rect.height)
                            else: 
                                container_trigger_rect = pygame.Rect(furniture_rect.right, furniture_rect.top, TILE_SIZE, furniture_rect.height)
                                
                            new_container = Container(self, container_main_rect, container_trigger_rect, capacity=1)
                            room_containers.append(new_container)
                        
                        furniture_tile_width: int = round(furniture_rect.width / TILE_SIZE)
                        furniture_tile_height: int = round(furniture_rect.height / TILE_SIZE)
                        
                        # if room_id == "0":
                        #     for row in pathfinding_grid:
                        #         print(row) 
                        
                        furniture_start_i = furniture["indexes"][0] - room_data["indexes"][0]
                        furniture_start_j = furniture["indexes"][1] - room_data["indexes"][1]
                        
                        # if room_id == "0":
                        #     print(furniture_start_i, furniture_start_i + furniture_tile_width)
                        #     print(furniture_start_j, furniture_start_j + furniture_tile_height)
                            
                        for i in range(furniture_start_i, furniture_start_i + furniture_tile_width):
                            for j in range(furniture_start_j, furniture_start_j + furniture_tile_height):
                                pathfinding_grid[j][i] = 0
                                
                        all_furnitures.remove(furniture)
                    
                # Place Food
                for food_data in all_foods[:]:
                    if (
                        (room_data["indexes"][0] <= food_data["indexes"][0] <= (food_data["indexes"][0] + room_data["width"]))
                        and  
                        (room_data["indexes"][1] <= food_data["indexes"][1] <= ((food_data["indexes"][1] + room_data["height"])))
                    ):
                        food_surface: pygame.Surface = get_from_dict(self.assets, food_data["asset"].split(os.path.sep), None)
                        food_surface.set_colorkey("black")
                        
                        food_trigger_rect = pygame.Rect(
                            food_data["trigger_tile"][0] * TILE_SIZE,
                            food_data["trigger_tile"][1] * TILE_SIZE,
                            TILE_SIZE,
                            TILE_SIZE
                        )
                        
                        new_food = Food(
                            self,
                            int(food_data["indexes"][0] * TILE_SIZE + TILE_SIZE // 2),
                            int(food_data["indexes"][1] * TILE_SIZE + TILE_SIZE // 2),
                            surface=food_surface,
                            trigger_rect=food_trigger_rect
                        )
                        
                        room_foods.append(new_food)
                        all_foods.remove(food_data)
                        floor_foods.append(new_food)
                        # print("food_added", new_food)             
                
                room: Room = {
                    "room_id": room_id,
                    **room_data,
                    "pixel_width": pixel_width,
                    "pixel_height": pixel_height,
                    "furnitures": room_furnitures,
                    "surface": room_surface,
                    "walls": room_walls,
                    "position": room_position,
                    # "npcs": room_npcs,
                    "npcs": [],
                    "doors": [],
                    "containers": room_containers,
                    "foods": room_foods,
                    "rect": pygame.Rect(*room_position, pixel_width, pixel_height),
                    "pathfinding_grid": pathfinding_grid,
                    "allowed_disguises": set(
                        [
                            disguise.split(os.path.sep)[-2] 
                            for disguise in room_data.get("allowed_disguises", [])
                        ]
                    ),
                    "music_trigger": room_data.get("music_trigger", None)
                }
                
                self.level_rooms[floor_level][room_id] = room
                
            # Place Doors
            for door_data in all_doors:
                
                door_x, door_y = door_data["indexes"][0] * TILE_SIZE, door_data["indexes"][1] * TILE_SIZE
                
                room_1_id: str = door_data["neighbors_rooms"][0]
                room_1_left: int = door_data["neighbors_tiles"][0][0] * TILE_SIZE
                room_1_top: int = door_data["neighbors_tiles"][0][1] * TILE_SIZE
                
                room_1_width: int = (door_data["neighbors_tiles"][1][0] + 1) * TILE_SIZE - room_1_left
                room_1_height: int = (door_data["neighbors_tiles"][1][1] + 1) * TILE_SIZE - room_1_top
                
                room_1_trigger_rect: pygame.Rect = pygame.Rect(
                    room_1_left,
                    room_1_top,
                    room_1_width,
                    room_1_height
                )
                
                room_2_id: str = door_data["neighbors_rooms"][1]
                room_2_left: int = door_data["neighbors_tiles"][2][0] * TILE_SIZE
                room_2_top: int = door_data["neighbors_tiles"][2][1] * TILE_SIZE
                
                room_2_width: int = (door_data["neighbors_tiles"][3][0] + 1) * TILE_SIZE - room_2_left
                room_2_height: int = (door_data["neighbors_tiles"][3][1] + 1) * TILE_SIZE - room_2_top
                
                room_2_trigger_rect: pygame.Rect = pygame.Rect(
                    room_2_left,
                    room_2_top,
                    room_2_width,
                    room_2_height
                )
                
                if self.level_rooms[floor_level][room_1_id]["rect"].collidepoint(room_2_trigger_rect.center):
                    room_2_id, room_1_id = room_1_id, room_2_id
                
                trigger_rects: dict[str, pygame.Rect] = {
                    room_1_id: room_1_trigger_rect,
                    room_2_id: room_2_trigger_rect,
                }
                
                door_surf: pygame.Surface = get_from_dict(self.assets, door_data["asset"].split(os.path.sep), None)
                floor_surf: pygame.Surface = get_from_dict(self.assets, self.level_rooms[floor_level][room_1_id]["floor_tile"].split(os.path.sep) + ["0"], None)
                
                door_surfaces: DoorSurfaces = {
                    "door_surface": door_surf,
                    "floor_surface": floor_surf
                }
                
                new_door = Door(
                    self,
                    x=door_x,
                    y=door_y,
                    rotation=door_data["rotation"],
                    surfaces=door_surfaces,
                    trigger_rects=trigger_rects
                )
                
                self.level_rooms[floor_level][room_1_id]["doors"].append(new_door)
                self.level_rooms[floor_level][room_2_id]["doors"].append(new_door)
                
                self.doors[floor_level].append(new_door)

                # Generate room graph links
                if self.room_graph_links[floor_level].get(room_1_id, None) is None:
                    self.room_graph_links[floor_level][room_1_id] = []
                    
                if self.room_graph_links[floor_level].get(room_2_id, None) is None:
                    self.room_graph_links[floor_level][room_2_id] = []
                    
                self.room_graph_links[floor_level][room_1_id].append(room_2_id)
                self.room_graph_links[floor_level][room_2_id].append(room_1_id)
            
            all_npcs: list[NPCData] = get_from_dict(self.level_data, ["npc", floor_level], [])[:]
        
            # Place NPC and player
            for npc_data in all_npcs[:]:
                # print(npc_data)
                for room_id, room_data in floor_data.items():
                    if (
                        ((room_data["indexes"][0] * TILE_SIZE) <= npc_data["position"][0] <= ((room_data["indexes"][0] + room_data["width"]) * TILE_SIZE))
                        and  
                        ((room_data["indexes"][1] * TILE_SIZE) <= npc_data["position"][1] <= ((room_data["indexes"][1] + room_data["height"]) * TILE_SIZE))
                    ):
                        is_player: bool = npc_data.get("is_player", False)
                        is_guard: bool = npc_data.get("is_guard", False)
                        is_target: bool = npc_data.get("is_target", False)
                        
                        disguise_surfaces: dict[str, pygame.Surface] = get_from_dict(self.assets, npc_data["disguise"].split(os.path.sep), {})
                        
                        disguise_data: DisguiseData = {
                            "name": npc_data["disguise"].split(os.path.sep)[1],
                            **disguise_surfaces
                        }
                        
                        character_surfaces: dict[str, pygame.Surface] = get_from_dict(self.assets, npc_data["type"].split(os.path.sep), {})
                                                
                        character_data: CharacterData = {
                            "name": npc_data["type"].split(os.path.sep)[1],
                            **character_surfaces
                        }
                        
                        # print(disguise_data)
                        
                        NPCClass = Player if is_player else (Guard if is_guard else Civilian)
                        
                        # Create NPC paths
                        npc_paths: list[NPCPathData] = npc_data.get("path", [])
                        
                        for path in npc_paths:
                            # Check food interaction
                            if path["action_type"] == NPCActionType.food_interaction:
                                # print("food interaction")
                                for food in level_foods[floor_level]:
                                    # print(food.rect.center)
                                    if food.rect.collidepoint(path["position"]):
                                        path["position"] = food.trigger_rect.center
                                        path["metadata"] = {
                                            "food": food
                                        }
                                        break
                                
                        
                        new_npc = NPCClass(
                            self,
                            npc_data["position"][0],
                            npc_data["position"][1],
                            npc_data["rotation"] * 90,
                            disguise=disguise_data,
                            character=character_data,
                            is_target=is_target,
                            room_id=room_id,
                            floor_id=floor_level,
                            paths=npc_paths,
                            check_trespass=npc_data.get("check_trespass", False),
                            music_trigger=npc_data.get("music_trigger", None)
                        )
                        
                        if is_player and self.player is None:
                            self.player = new_npc
                        else:
                            self.level_rooms[floor_level][room_id]["npcs"].append(new_npc)
                        
                        all_npcs.remove(npc_data)
        
        self.current_floor = "0"
        self.has_killed_all_targets = False
        
        
    def manage_npcs(self, all_events: list[pygame.Event]) -> None:
        
        targets_alive: int = 0
        for room in self.level_rooms[self.current_floor].values():
            for npc in room["npcs"]:
                targets_alive += npc.is_target and npc.alive
                npc.update()
        
        self.has_killed_all_targets = not bool(targets_alive)     
                
        self.player.update(all_events=all_events)
        self.camera.x = int(self.player.x - self.window.get_width() / 2)
        self.camera.y = int(self.player.y - self.window.get_height() / 2)
    
    def manage_doors(self) -> None:
        for door in self.doors[self.current_floor]:
            door.update()
            
        # Test open / close
        if pygame.key.get_pressed()[pygame.K_o]:
            for door in self.doors[self.current_floor]:
                door.open_door()
                
        # if pygame.key.get_pressed()[pygame.K_c]:
        #     for door in self.doors[self.current_floor]:
        #         door.cloose_door()
        
    def manage_music(self) -> None:
        if pygame.key.get_just_released()[pygame.K_m]:
            self.play_music(random.choice(os.listdir(self.TRACK_FOLDER)))
            
        self.jukebox.update()
        
        
    def play_music(self, track_name: str, force: bool = False) -> bool:
        if (
            not force
            and self.current_track_playing is not None
            and self.current_track_playing in MUSIC_PARAMS["hostile_musics"]
        ): return False
        
        self.jukebox.play(
            os.path.join(self.TRACK_FOLDER, track_name)
        )
        
        return True
            
        
    def draw(self) -> None:
        self.window.fill(BACKGROUND_COLOR)
        self.draw_rooms(draw_collisions=False)
        self.draw_foods()
        self.draw_doors()
        self.draw_npcs()
        self.draw_exits()
        self.draw_hud()
        
    def draw_exits(self) -> None:
        
        self.exit_icon.set_alpha((
            230 if (self.has_killed_all_targets and int(time.time()) % 2) 
            else 100
        ))
        
        for exit_area in self.exit_areas[self.player.floor_id]:
            self.window.blit(
                self.exit_icon,
                self.camera.convert_pos((
                    exit_area["rect"].centerx - int(self.exit_icon.get_width() / 2),
                    exit_area["rect"].centery - int(self.exit_icon.get_height() / 2)
                ))
            )
            
        
    def draw_hud(self) -> None:
        # Draw available actions
        top: int = 10
        for action_index, action_key in enumerate(self.player.available_actions):
            
            is_selected_action: bool = self.player.action_menu_index == action_index
            
            text = action_key.replace("_", " ").title()
            
            text_surf = self.fonts["player_actions"].render(text, True, "lightblue" if is_selected_action else "white")
            self.window.blit(text_surf, (10, top))
            top += text_surf.get_height() + 10
            
        self.rating_system.draw()
        
    def draw_foods(self) -> None:
        for room in self.level_rooms[self.current_floor].values():
            for food in room["foods"]:
                food.draw()
        
    def draw_doors(self) -> None:
        floor_doors = self.doors[self.current_floor]
                
        for door in floor_doors:
            door.draw()
        
    def draw_npcs(self) -> None:
        
        consious_floor_npcs: list[NPC] = []
        
        key_pressed = pygame.key.get_pressed()
        
        for room in self.level_rooms[self.current_floor].values():
            for npc in room["npcs"]:
                
                if not npc.hidden:
                    npc.draw()
                    
                if npc.metadata.get("marked_nearest", False):
                    rect_copy = npc.rect.copy()
                    rect_copy.topleft = self.camera.convert_pos(rect_copy.topleft)
                    pygame.draw.rect(
                        self.window,
                        "blue",
                        rect_copy,
                        width=2
                    )
                
                # For Debug
                if key_pressed[pygame.K_c] and "marked_nearest" in npc.metadata:
                    del npc.metadata["marked_nearest"]
                    
                if not npc.inconsious: consious_floor_npcs.append(npc)
        
        # For Debug       
        if key_pressed[pygame.K_n]:
            nearest_npc = self.player.find_nearest_element(consious_floor_npcs, lambda n: n.rect.center)
            if nearest_npc is not None:
                nearest_npc.metadata["marked_nearest"] = True
                
        self.player.draw()
    
    def draw_rooms(self, draw_collisions: bool = False) -> None:
        
        floor_rooms = self.level_rooms[self.current_floor]
        
        for room in floor_rooms.values():
            self.window.blit(room["surface"], self.camera.convert_pos(room["position"]))
            
            if draw_collisions:
                for wall_rect in room["walls"]:
                    wall_rect = wall_rect.copy()
                    wall_rect.topleft = self.camera.convert_pos(wall_rect.topleft)
                    pygame.draw.rect(self.window, "red", wall_rect, width=2)
                    
                for _, __, furniture_rect in room["furnitures"]:
                    furniture_rect.topleft = self.camera.convert_pos(furniture_rect.topleft)
                    pygame.draw.rect(self.window, "red", furniture_rect, width=2)
                    
    def update(self, all_events: list[pygame.Event]) -> None:
        self.scheduler.update()
        self.manage_npcs(all_events=all_events)
        self.manage_doors()
        self.rating_system.update()
        self.manage_music()
        
    def run(self) -> None:
        while self.run_loop:
                    
            all_events: list[pygame.Event] = pygame.event.get()
            
            key_pressed = pygame.key.get_pressed()
            
            for event in all_events:
                if event.type == pygame.QUIT or ((event.type == pygame.KEYDOWN) and (event.key == pygame.K_ESCAPE)):
                    self.run_loop = False
                    
            self.update(all_events=all_events)
            
            self.draw()
            pygame.display.update()
            self.clock.tick(FPS)
            
    @property
    def current_track_playing(self) -> str | None:
        if self.jukebox.current_track_playing is None:
            return None
        
        return self.jukebox.current_track_playing.split(os.path.sep)[-1]