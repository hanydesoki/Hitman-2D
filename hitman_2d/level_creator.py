import os
import json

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
from .button import Button
from .segmented_control import SegmentedControl
from .text_display import TextDisplay
from .selectable_asset import SelectableAsset, ToggleableAsset
from .json_editor import JSONEditor
from .text_field import TextField
from .checkbox import Checkbox
from .dropdown import Dropdown
from .rectangle_selection import RectangleSelection

class LevelCreator:
    
    neighbors_tile_food_rotation: dict[int, tuple[int, int]] = {
        0: (-1, 0),
        1: (0, 1),
        2: (1, 0),
        3: (0, -1)
    }
    
    npc_path_action_labels: dict[NPCActionType, str] = {
        NPCActionType.wait: "Wait",
        NPCActionType.smoke: "Smoke",
        NPCActionType.food_interaction: "Food Interaction",
    }
    
    def __init__(self, level_path: str, asset_path: str):
        pygame.init()
        
        self.window: pygame.Surface = pygame.display.set_mode(SCREEN_SIZE)
        
        self.level_path: str = level_path
        self.asset_path: str = asset_path
        
        self.level_data: LevelData = {}
        
        if os.path.exists(level_path):
            with open(level_path, "r") as f:
                self.level_data = json.load(f)
                
        self.assets: dict = load_assets(asset_path)
        
        self.run_loop: bool = True
        self.clock: pygame.Clock = pygame.Clock()
        
        self.camera: Camera = Camera()
        
        self.fonts: dict[str, pygame.Font] = {
            "debug": pygame.font.SysFont("Arial", 25),
            "npc_path": pygame.font.SysFont("Arial", 20)
        }
        
        # Menu side menu layout
        self.save_button = Button(
            x=10,
            y=10,
            key="save",
            label="Save"
        )
        
        # Switch mode menu
        self.menu_control = SegmentedControl(
            options={
                "room": "Room",
                "door": "Door",
                # "tiles": "Tiles",
                "furniture": "Furniture",
                "food": "Food",
                # "player": "Player",
                "npc": "NPC",
                "npc_path": "NPC Path",
                "throw_up_location": "Throw up area",
                "exit": "Exit"
            },
            x=10,
            y=self.save_button.rect.bottom + 10,
            key="menu_mode",
            label="Mode",
            allow_multiselect=False,
            require_selection=True,
            max_width=LEFT_SIDEBAR_MENU_WIDTH - 20
        )
        
        self.current_floor: int = 0

        self.floor_up = Button(
            x=10,
            y=self.menu_control.bottom + 10,
            key="up_floor",
            label="Floor +"
        )
        
        self.floor_down = Button(
            x=self.floor_up.rect.right + 10,
            y=self.menu_control.bottom + 10,
            key="down_floor",
            label="Floor -"
        )
        
        # Mode Layout
        self.menu_layout: dict[str, list] = {}
        self.setup_menu_layout()
        
        # Room menu states
        self.selected_room_wall: str = None
        self.selected_room_floor: str = None
        # self.room_width: int = 3
        # self.room_height: int = 3
        self.room_rectangle_selection: RectangleSelection = RectangleSelection(self)
        self.is_placing_room: bool = False
        self.selected_room_id: str | None = None
        self.valid_room_placement: bool = False
        self.room_allowed_disguises: list[str] = []
        self.room_music_trigger: str | None = None
        
        # Furniture menu states
        self.selected_furniture: FurnitureData = None
        self.is_placing_furniture: bool = False
        self.selected_furniture_asset: str = None
        self.selected_furniture_body_see_through: bool = False
        self.selected_furniture_player_see_through: bool = False
        
        # Door menu states
        self.selected_door: DoorData = None
        self.is_placing_door: bool = False
        self.selected_door_asset: str  = None
        
        # NPC menu states
        self.selected_npc: NPCData = None
        self.is_placing_npc: bool = False
        self.selected_npc_type: str = None
        self.selected_npc_disguise: str = None
        self.npc_music_trigger: str | None = None
        
        # NPC path menu states
        self.selected_pathed_npc: NPCData = None
        self.selected_npc_path: NPCPathData = None
        self.is_placing_npc_path: bool = False
        
        # Food menu states
        self.selected_food: FoodData = None
        self.is_placing_food: bool = False
        self.selected_food_asset: str = None
        
        # Throw up menu states
        self.selected_throw_up_area: ThrowUpAreaData = None
        self.is_placing_throw_up_area: bool = False
        
        self.throw_up_surf = pygame.Surface((TILE_SIZE, TILE_SIZE))
        pygame.draw.rect(
            self.throw_up_surf,
            [0, 100, 0],
            (0, 0, TILE_SIZE, TILE_SIZE),
            width=3
        )
        
        pygame.draw.line(
            self.throw_up_surf,
            [0, 100, 0],
            start_pos=(int(TILE_SIZE / 2), int(TILE_SIZE * 0.2)),
            end_pos=(int(TILE_SIZE / 2), int(TILE_SIZE * 0.8))
        )
        pygame.draw.lines(
            self.throw_up_surf,
            [0, 100, 0],
            closed=False,
            points=[
                [int(TILE_SIZE / 2) - int(TILE_SIZE * 0.2), int(TILE_SIZE * 0.2) + int(TILE_SIZE * 0.2)],
                [int(TILE_SIZE / 2), int(TILE_SIZE * 0.2)],
                [int(TILE_SIZE / 2) + int(TILE_SIZE * 0.2), int(TILE_SIZE * 0.2) + int(TILE_SIZE * 0.2)]
            ]
        )
        
        # self.json_editor: JSONEditor | None = JSONEditor(
        #     {
        #         "name": "John",
        #         "type": "civilian"
        #     },
        #     x=self.screen_width - RIGTH_SIDEBAR_MENU_WIDTH + 10,
        #     y=10,
        #     width=RIGTH_SIDEBAR_MENU_WIDTH - 20,
        #     key="params"
        # )
        
        # Exit level menu state
        self.selected_exit: ExitData | None = None
        self.exit_rectangle_selection: RectangleSelection = RectangleSelection(self, min_width=1, min_height=1)
        self.is_placing_exit: bool = False 
        
        self.json_editor = None
    
    def setup_menu_layout(self) -> None:
        self.menu_layout: dict[str, list] = {}
        
        for menu_key, menu_widgets in MENU_LAYOUT.items():
            self.menu_layout[menu_key] = []
            top: int = self.floor_down.bottom + 20
            
            for widget_key, widget_infos in menu_widgets.items():
                # print(widget_key, widget_infos)
                widget_type: str = widget_infos["type"]
                
                if widget_type == "button":
                    text: str = widget_infos.get("text", "")
                    label: str = widget_infos.get("label", "")
                    text_display = TextDisplay(
                       text, 10,
                       top 
                    )
                    button = Button(
                        text_display.right + 10,
                        top,
                        key=widget_key,
                        label=label
                    )
                    
                    self.menu_layout[menu_key].extend([text_display, button])
                    
                    top = max(text_display.bottom, button.bottom) + 10
                    
                elif widget_type == "assets":
                    label: str = widget_infos.get("label", "")
                    asset_path: list[str] = widget_infos["path"]
                    assets = get_from_dict(self.assets, asset_path, {})
                    surfaces: dict[str, pygame.Surface] = {
                        os.path.join(*asset_path, k): s 
                        for k, s in find_all_element_from_type(assets, [pygame.Surface]).items()
                    }
                    text_display = TextDisplay(label, 10, top, size=20)
                    self.menu_layout[menu_key].append(text_display)
                    top = text_display.bottom + 20
                    left = 10
                    for surf_key, surf in surfaces.items():
                        if widget_infos.get("filter", {}).get("type", "") == "equal" and widget_infos.get("filter", {}).get("value", "") != surf_key.split(os.path.sep)[-1]:
                            continue
                        
                        if left + surf.get_width() + 10 > LEFT_SIDEBAR_MENU_WIDTH:
                            left = 10
                            top += surf.get_height() + 10
                        
                        if widget_infos.get("toggleable", False):
                            selectable_asset = ToggleableAsset(
                                x=left,
                                y=top,
                                surf=surf,
                                key=surf_key,
                                colorkey="black",
                                toggled=False
                            )
                        else:
                            selectable_asset = SelectableAsset(
                                x=left,
                                y=top,
                                surf=surf,
                                key=surf_key,
                                colorkey="black"
                            )
                        self.menu_layout[menu_key].append(selectable_asset)
                        
                        left += surf.get_width() + 10     
                                       
                    top += surf.get_height() + 20
                elif widget_type == "checkbox":
                    left = 10
                    
                    label: str = widget_infos.get("label", "")
                    checkbox: Checkbox = Checkbox(left, top, widget_key, label, widget_infos.get("default_value", False))
                    self.menu_layout[menu_key].append(checkbox)
                    
                    top = checkbox.bottom + 20
                elif widget_type == "dropdown":
                    left = 10
                    
                    dropdown: Dropdown = Dropdown(
                        left,
                        top,
                        widget_key,
                        widget_infos["options"],
                        none_option=widget_infos.get("none_option", None),
                        label=widget_infos.get("label", None)
                    )
                    
                    self.menu_layout[menu_key].append(dropdown)
                    
                    top += dropdown.widget_height + 10
                    
                    
    def convert_game_pos(self, pos: tuple[int, int]) -> tuple[int, int]:
        """
        Convert any position from the level render screen to the window screen.
        It takes account of the sidebar menus.
        """
        return pos[0] + LEFT_SIDEBAR_MENU_WIDTH, pos[1]
    
    def screen_mouse_pos(self) -> tuple[int, int] | None:
        mouse_pos = pygame.mouse.get_pos()
        render_mouse_pos = mouse_pos[0] - LEFT_SIDEBAR_MENU_WIDTH, mouse_pos[1]
        
        if LEFT_SIDEBAR_MENU_WIDTH < mouse_pos[0] < self.screen_width - RIGTH_SIDEBAR_MENU_WIDTH:
            return (
                (render_mouse_pos[0] + self.camera.x),
                (render_mouse_pos[1] + self.camera.y),
            )
        
        return None
        
    def current_mouse_indexes(self) -> tuple[int, int] | None:
        
        screen_pos = self.screen_mouse_pos()
        
        if screen_pos is not None:
            
            x = screen_pos[0] / TILE_SIZE
            y = screen_pos[1] / TILE_SIZE
            
            if x < 0: x -= 1
            if y < 0: y -= 1
    
            return int(x), int(y)
            
        
        return None
    
    def manage_button(self) -> None:
        if self.floor_up.is_clicked():
            self.current_floor += 1
            
        if self.floor_down.is_clicked():
            self.current_floor -= 1
            
        if self.save_button.is_clicked():
            with open(self.level_path, "w") as f:
                json.dump(self.level_data, f)
    
    
    def draw_grid(self) -> None:
        number_tile_x: int = int(self.render_screen_width / TILE_SIZE) + 1
        number_tile_y: int = int(self.render_screen_height / TILE_SIZE) + 1
        start_pos_x: int = TILE_SIZE - self.camera.x % TILE_SIZE
        start_pos_y: int = TILE_SIZE - self.camera.y % TILE_SIZE
        for i in range(number_tile_x):
            main_line = -1 <= (i * TILE_SIZE + self.camera.x) / TILE_SIZE < 0
            pygame.draw.line(
                self.window,
                (200, 200, 100) if main_line else (200, 200, 200),
                start_pos=self.convert_game_pos((start_pos_x + i * TILE_SIZE, 0)),
                end_pos=self.convert_game_pos((start_pos_x + i * TILE_SIZE, self.screen_height)),
                width=3 if main_line else 1
            )
            
        for i in range(number_tile_y):
            # print(i, (i * TILE_SIZE + self.camera.y) / TILE_SIZE)
            main_line = -1 <= (i * TILE_SIZE + self.camera.y) / TILE_SIZE < 0
            pygame.draw.line(
                self.window,
                (200, 200, 100) if main_line else (200, 200, 200),
                start_pos=self.convert_game_pos((0, start_pos_y + i * TILE_SIZE)),
                end_pos=self.convert_game_pos((self.render_screen_width, start_pos_y + i * TILE_SIZE)),
                width=3 if main_line else 1
            )
            
    def draw_sidebar_menu(self) -> None:
        pygame.draw.rect(
            self.window,
            SIDEBAR_BACKGROUND_COLOR,
            (0, 0, LEFT_SIDEBAR_MENU_WIDTH, self.screen_height)
        )
        
        pygame.draw.rect(
            self.window,
            SIDEBAR_BACKGROUND_COLOR,
            (self.screen_width - RIGTH_SIDEBAR_MENU_WIDTH, 0, RIGTH_SIDEBAR_MENU_WIDTH, self.screen_height)
        )
        
        self.draw_buttons()
        
        # Draw current layout
        for widget in self.menu_layout.get(self.menu_control.selected_values[0], [])[::-1]:
            if hasattr(widget, "update") and callable(widget.update):
                widget.update()
            widget.draw()
            
        if self.json_editor is not None:
            self.json_editor.draw()
        
    def draw_debug_menu(self) -> None:
        mouse_indexes = self.current_mouse_indexes()
        debug_dict: dict[str, str] = {
            "Floor": self.current_floor,
            "Current index": mouse_indexes,
            "Current position": self.screen_mouse_pos(),
            "Current_room_id": self.get_room_id_from_indexes(mouse_indexes, self.current_floor)
        }
        
        if self.current_mode == "room":
            debug_dict["Selected Room Floor"] = self.selected_room_floor
            debug_dict["Selected Room Wall"] = self.selected_room_wall
            # debug_dict["Room Width"] = self.room_width
            # debug_dict["Room Height"] = self.room_height
            debug_dict["Room Width"] = self.room_rectangle_selection.width
            debug_dict["Room Height"] = self.room_rectangle_selection.height
            debug_dict["Placing Room"] = self.is_placing_room
            debug_dict["Selected Room Id"] = self.selected_room_id
           
        elif self.current_mode == "furniture":
            debug_dict["Selected Furniture Asset"] = self.selected_furniture_asset
            debug_dict["Is Placing Furniture"] = self.is_placing_furniture
            if self.selected_furniture:
                debug_dict = debug_dict | {"Selected Furniture " + k: v for k, v in self.selected_furniture.items()}
                
        elif self.current_mode == "food":
            debug_dict["Selected Food Asset"] = self.selected_food_asset
            debug_dict["Is Placing Food"] = self.is_placing_food
            if self.selected_food:
                debug_dict = debug_dict | {"Selected Food " + k: v for k, v in self.selected_food.items()}
                
        elif self.current_mode == "door":
            debug_dict["Selected Door Asset"] = self.selected_door_asset
            debug_dict["Is placing door"] = self.is_placing_door
            if self.selected_door:
                debug_dict = debug_dict | {"Selected Door " + k: v for k, v in self.selected_door.items()}
        elif self.current_mode in "npc":
            debug_dict["Is placing NPC"] = self.is_placing_npc
            if self.selected_npc is not None:
                debug_dict = debug_dict | {"Selected NPC " + k: v for k, v in self.selected_npc.items()}
        elif self.current_mode == "npc_path":
            debug_dict["Is placing NPC Path"] = self.is_placing_npc_path
            if self.selected_pathed_npc is not None:
                debug_dict = debug_dict | {"Selected NPC " + k: v for k, v in self.selected_pathed_npc.items() if k != "path"}
            if self.selected_npc_path is not None:
                debug_dict = debug_dict | {"Selected NPC Path " + k: v for k, v in self.selected_npc_path.items()}
        elif self.current_mode == "throw_up_location":
            debug_dict["Is placing throw up area"] = self.is_placing_throw_up_area
            if self.selected_throw_up_area is not None:
                debug_dict = debug_dict | {"Selected Throw Up Area " + k: v for k, v in self.selected_throw_up_area.items()}
        elif self.current_mode == "exit":
            debug_dict["Is placing exit"] = self.is_placing_exit
            if self.selected_exit is not None:
                debug_dict = debug_dict | {"Selected Exit " + k: v for k, v in self.selected_exit.items()}
        
        top_draw: int = 0
        for label, value in debug_dict.items():
            surf = self.fonts["debug"].render(f"{label}: {value}", True, "white")
            rect = surf.get_rect(topright=(self.screen_width - RIGTH_SIDEBAR_MENU_WIDTH - 10, top_draw))
            top_draw += surf.get_height() + 5
            self.window.blit(surf, rect)
            
    def draw_buttons(self) -> None:
        buttons: list[Button] = [
            self.save_button,
            self.floor_up,
            self.floor_down
        ]
        
        for button in buttons:
            button.draw()
    
    def draw(self) -> None:
        self.draw_grid()
        self.draw_rooms()
        self.draw_furnitures()
        self.draw_foods()
        self.draw_doors()
        self.draw_npcs()
        self.draw_npc_paths()
        self.draw_throw_up_areas()
        self.draw_exits()
        self.draw_debug_menu()
        self.draw_sidebar_menu()
        
        self.menu_control.draw()
        
    def draw_exits(self) -> None:
        if not self.current_mode == "exit": return
        
        floor_exits: list[ExitData] = get_from_dict(
            self.level_data,
            [str(self.current_floor), "exit"],
            []
        )[:]
        
        if self.is_placing_exit and self.selected_exit is not None and self.selected_exit not in floor_exits:
           floor_exits.append(self.selected_exit)
           
        for exit_data in floor_exits:
            pygame.draw.rect(
                self.window,
                "orange" if exit_data is self.selected_exit else "red",
                (
                    *self.convert_game_pos(
                        self.camera.convert_pos(
                            (exit_data["indexes"][0] * TILE_SIZE, exit_data["indexes"][1] * TILE_SIZE)
                        )
                    ),
                    exit_data["width"] * TILE_SIZE,
                    exit_data["height"] * TILE_SIZE
                ),
                2
            )
        
    def draw_throw_up_areas(self) -> None:
        if not self.current_mode == "throw_up_location": return
        
        all_current_floor_throw_up: list[ThrowUpAreaData] = get_from_dict(
            self.level_data, 
            ["throw_up", str(self.current_floor)], 
            []
        )[:]
        
        if self.selected_throw_up_area is not None and self.selected_throw_up_area not in all_current_floor_throw_up:
            all_current_floor_throw_up.append(self.selected_throw_up_area)
        
        for throw_up_data in all_current_floor_throw_up:
            surf = pygame.transform.rotate(self.throw_up_surf, throw_up_data["rotation"] * 90)
            surf.set_colorkey("black")
            if throw_up_data is self.selected_throw_up_area:
                surf.set_alpha(150)
                
            self.window.blit(
                surf,
                self.camera.convert_pos(
                    self.convert_game_pos(
                        (throw_up_data["indexes"][0] * TILE_SIZE, throw_up_data["indexes"][1] * TILE_SIZE)
                    )
                )
            )
        
    def draw_npc_paths(self) -> None:
        if self.current_mode != "npc_path": return
        
        # screen_mouse_pos = self.screen_mouse_pos()
        current_mouse_indexes = self.current_mouse_indexes()
        
        if self.selected_pathed_npc is not None:
            npc_paths: list[NPCPathData] = self.selected_pathed_npc.get("path", [])[:]
            
            if self.is_placing_npc_path and self.selected_npc_path not in npc_paths:
                npc_paths.append(self.selected_npc_path)
            
            for path_index, path in enumerate(npc_paths):
                text = str(path_index)
                if (
                    (path is self.selected_npc_path)
                    or 
                    (
                        (current_mouse_indexes is not None) 
                        and
                        (list(current_mouse_indexes) == [int(path["position"][0] / TILE_SIZE), int(path["position"][1] / TILE_SIZE)])
                    )
                ):
                    text: str = f"{path_index}: {self.npc_path_action_labels[path['action_type']]} ({path["time"]} f)"
                    
                text_surf = self.fonts["npc_path"].render(text, True, "blue")
                
                self.window.blit(
                    text_surf, 
                    self.camera.convert_pos(self.convert_game_pos((
                        int(path["position"][0] - text_surf.get_width() / 2),
                        int(path["position"][1] - text_surf.get_height() / 2)
                    )))
                )
                
                
                
        
    def draw_npcs(self) -> None:
        
        all_npcs: list[NPCData] = get_from_dict(self.level_data, ["npc", str(self.current_floor)], [])[:]
        
        is_placing_npc: bool = self.current_mode == "npc" and self.is_placing_npc and self.selected_npc
        
        if is_placing_npc:
            all_npcs.append(self.selected_npc)
            
        for npc in all_npcs:
            
            npc_top_head_surf: pygame.Surface = get_from_dict(
                self.assets, 
                npc["type"].split(os.path.sep) + ["top_head"], 
                pygame.Surface((TILE_SIZE, TILE_SIZE))
            )
            
            npc_shoulder_surf: pygame.Surface = get_from_dict(
                self.assets, 
                npc["disguise"].split(os.path.sep) + ["shoulder"], 
                pygame.Surface((TILE_SIZE, TILE_SIZE))
            )
            
            # print(npc["type"].split(os.path.sep) + ["shoulder"], self.assets)
            # print(npc_shoulder_surf, npc_top_head_surf)
            
            preview_surf = pygame.Surface((
                max(npc_top_head_surf.get_width(), npc_shoulder_surf.get_width()),
                max(npc_top_head_surf.get_height(), npc_shoulder_surf.get_height())
            ))
            
            preview_surf.fill("black")
            
            preview_surf.blit(
                npc_shoulder_surf, 
                (
                    (preview_surf.get_width() // 2) - npc_shoulder_surf.get_width() // 2,
                    (preview_surf.get_height() // 2) - npc_shoulder_surf.get_height() // 2,
                )
            )
            
            preview_surf.blit(
                npc_top_head_surf, 
                (
                    (preview_surf.get_width() // 2) - npc_top_head_surf.get_width() // 2,
                    (preview_surf.get_height() // 2) - npc_top_head_surf.get_height() // 2,
                )
            )
            
            
            preview_surf = pygame.transform.rotate(preview_surf, npc["rotation"] * 90)
            
            preview_surf.set_colorkey("black")
            
            if is_placing_npc and npc is self.selected_npc:
                preview_surf.set_alpha(180)
            
            self.window.blit(
                preview_surf,
                self.convert_game_pos(
                    self.camera.convert_pos((
                        npc["position"][0] - preview_surf.get_width() // 2,
                        npc["position"][1] - preview_surf.get_height() // 2
                    ))
                )
            )
            
    def draw_foods(self) -> None:
            
        all_foods: list[FoodData] = get_from_dict(self.level_data, ["food", str(self.current_floor)], [])[:]
        is_placing_food: bool = self.current_mode == "food" and self.is_placing_food and self.selected_food
        
        if is_placing_food:
            all_foods.append(self.selected_food)
            
        for i, food in enumerate(all_foods):
            
            preview_surf: pygame.Surface = pygame.transform.rotate(
                get_from_dict(self.assets, food["asset"].split(os.path.sep), None),
                # food["rotation"] * 90
                0
            )
            
            preview_surf.set_colorkey("black")
            
            
            if is_placing_food and i == (len(all_foods) - 1):
                preview_surf.set_alpha(180)
            
            self.window.blit(
                preview_surf,
                self.convert_game_pos(
                    self.camera.convert_pos((
                        food["indexes"][0] * TILE_SIZE,
                        food["indexes"][1] * TILE_SIZE
                    ))
                )
            )
            
            pygame.draw.rect(
                self.window,
                "purple",
                (*self.convert_game_pos(self.camera.convert_pos((food["trigger_tile"][0] * TILE_SIZE, food["trigger_tile"][1] * TILE_SIZE))), TILE_SIZE, TILE_SIZE),
                width=2
            )
    
    def draw_furnitures(self) -> None:
        
        all_furnitures: list[FurnitureData] = get_from_dict(self.level_data, ["furnitures", str(self.current_floor)], [])[:]
        is_placing_furniture: bool = self.current_mode == "furniture" and self.is_placing_furniture and self.selected_furniture
        
        if is_placing_furniture:
            all_furnitures.append(self.selected_furniture)
            
        for i, furniture in enumerate(all_furnitures):
            
            preview_surf: pygame.Surface = pygame.transform.rotate(
                get_from_dict(self.assets, furniture["asset"].split(os.path.sep), None),
                furniture["rotation"] * 90
            )
            
            preview_surf.set_colorkey("black")
            
            
            if is_placing_furniture and i == (len(all_furnitures) - 1):
                preview_surf.set_alpha(180)
            
            self.window.blit(
                preview_surf,
                self.convert_game_pos(
                    self.camera.convert_pos((
                        furniture["indexes"][0] * TILE_SIZE,
                        furniture["indexes"][1] * TILE_SIZE
                    ))
                )
            )
            
    def draw_doors(self) -> None:
        all_doors: list[DoorData] = get_from_dict(self.level_data, ["doors", str(self.current_floor)], [])[:]
        is_placing_door: bool = self.current_mode == "door" and self.is_placing_door and self.selected_door
        
        if is_placing_door:
            all_doors.append(self.selected_door)
            
        for i, door in enumerate(all_doors):
            
            door_surf_1: pygame.Surface = pygame.transform.flip(
                get_from_dict(self.assets, door["asset"].split(os.path.sep), None),
                flip_x=False,
                flip_y=False
            )
                
            door_surf_2 = pygame.transform.flip(
                door_surf_1, 
                flip_x=True, 
                flip_y=False
            )
            
            preview_surf = pygame.Surface((TILE_SIZE * 2, TILE_SIZE))
            
            preview_surf.blit(door_surf_1, (0, 0))
            preview_surf.blit(door_surf_2, (TILE_SIZE, 0))
            
            preview_surf = pygame.transform.rotate(preview_surf, door["rotation"] * 90)
            
            preview_surf.set_colorkey("black")
            
            if is_placing_door and i == (len(all_doors) - 1):
                preview_surf.set_alpha(180)
            
            self.window.blit(
                preview_surf,
                self.convert_game_pos(
                    self.camera.convert_pos((
                        door["indexes"][0] * TILE_SIZE,
                        door["indexes"][1] * TILE_SIZE
                    ))
                )
            )
        
    def draw_rooms(self) -> None:
        all_rooms: dict[str, RoomData] = get_from_dict(self.level_data, ["rooms", str(self.current_floor)], {})
        # Rooms
        for room_id, room_obj in all_rooms.items():
            indexes: tuple[int, int] = room_obj["indexes"]
            start_x, start_y = indexes
            end_x, end_y = start_x + room_obj["width"], start_y + room_obj["height"]
            
            for i in range(start_x, end_x):
                for j in range(start_y, end_y):
                    is_wall = (i in [start_x, end_x - 1]) or j in [start_y, end_y - 1]
                    
                    selected_tile_path = room_obj["wall_tile" if is_wall else "floor_tile"]
                    
                    if not is_wall:
                        tile_number = int((i + j) % 2)
                        selected_tile_path = os.path.join(selected_tile_path, str(tile_number))
  
                    surf: pygame.Surface = get_from_dict(self.assets, selected_tile_path.split(os.path.sep))
                    
                    self.window.blit(
                        surf,
                        self.convert_game_pos(
                            self.camera.convert_pos((i * TILE_SIZE, j * TILE_SIZE))
                        )
                    )
            
            # Only the selected_room is highlighted      
            if self.current_mode == "room" and self.selected_room_id is not None and self.selected_room_id != room_id:
                dark_highlight_surf = pygame.Surface((room_obj["width"] * TILE_SIZE, room_obj["height"] * TILE_SIZE))
                dark_highlight_surf.set_alpha(100)
                
                self.window.blit(
                    dark_highlight_surf,
                    self.convert_game_pos(
                        self.camera.convert_pos((start_x * TILE_SIZE, start_y * TILE_SIZE))
                    )
                )
                
                    
        # Draw room preview when placing it
        if self.current_mode == "room":
            mouse_index = self.current_mouse_indexes()
            if self.is_placing_room and mouse_index is not None:
                
                topleft = self.convert_game_pos(
                    self.camera.convert_pos((mouse_index[0] * TILE_SIZE, mouse_index[1] * TILE_SIZE))
                )

                pygame.draw.rect(
                    self.window,
                    "green" if self.valid_room_placement else "red",
                    # (
                    #     *topleft,
                    #     TILE_SIZE * self.room_width,
                    #     TILE_SIZE * self.room_height
                    # ),
                    self.room_rectangle_selection.get_draw_rect(),
                    5
                )
        
    def manage_menu(self, all_events: list[pygame.Event]) -> None:
        if self.current_mode == "room":
            self.manage_room_menu(all_events)
        elif self.current_mode == "exit":
            self.manage_exit_menu(all_events)
        elif self.current_mode == "furniture":
            self.manage_furniture_menu(all_events)
        elif self.current_mode == "door":
            self.manage_door_menu(all_events)
        elif self.current_mode == "npc":
            self.manage_npc_menu(all_events)
        elif self.current_mode == "npc_path":
            self.manage_npc_path_menu(all_events)
        elif self.current_mode == "food":
            self.manage_food_menu(all_events)
        elif self.current_mode == "throw_up_location":
            self.manage_throw_up_menu(all_events)
            
        if self.json_editor is not None:
            self.json_editor.update(all_events)
            
    def manage_food_menu(self, all_events: list[pygame.Event]) -> None:
        key_pressed = pygame.key.get_pressed()
        left_clicked: bool = False
        right_clicked: bool = False
        scroll_y: int = 0
        mouse_pressed = pygame.mouse.get_pressed()
                    
        ctrl_pressed = key_pressed[pygame.K_LCTRL]
        
        mouse_indexes = self.current_mouse_indexes()
        screen_mouse_pos = self.screen_mouse_pos()
        
        for event in all_events:
            # if event.type == pygame.MOUSEWHEEL:
            #     attr_name: str = "room_width" if ctrl_pressed else "room_height"
            #     setattr(
            #         self,
            #         attr_name,
            #         max(3, getattr(self, attr_name, 0) + event.y)
            #     )
                
            if event.type == pygame.MOUSEBUTTONDOWN and mouse_pressed[0]:
                left_clicked = True
            if event.type == pygame.MOUSEBUTTONDOWN and mouse_pressed[2]:
                right_clicked = True
            if event.type == pygame.MOUSEWHEEL:
                scroll_y = event.y
                
        # Asset selection    
        for selectable_asset in (w for w in self.menu_layout["food"] if isinstance(w, SelectableAsset)):
            if selectable_asset.is_clicked() or (self.selected_food_asset is None):
                self.selected_food_asset = selectable_asset.key
                
                self.selected_food = {
                    "indexes": [0, 0],
                    "asset": self.selected_food_asset,
                    "rotation": 0,
                    "trigger_tile": [-1, 0]
                }
                
                self.is_placing_food = True

            
        has_selected_food: bool = False
        # Food selection
        if left_clicked and not self.is_placing_food and screen_mouse_pos is not None:
            all_foods: list[FoodData] = get_from_dict(self.level_data, ["food", str(self.current_floor)], [])
            for food_data in all_foods:
                surf: pygame.Surface = pygame.transform.rotate(
                        get_from_dict(
                        self.assets, 
                        food_data["asset"].split(os.path.sep), 
                        pygame.Surface((TILE_SIZE, TILE_SIZE))
                    ),
                    food_data["rotation"] * 90
                )

                rect = surf.get_rect(topleft=(food_data["indexes"][0] * TILE_SIZE, food_data["indexes"][1] * TILE_SIZE))
                # print(rect, screen_mouse_pos, rect.collidepoint(screen_mouse_pos))
                if rect.collidepoint(screen_mouse_pos):
                    all_foods.remove(food_data)
                    self.selected_food = food_data
                    self.selected_food_asset = food_data["asset"]
                    self.is_placing_food = True
                    has_selected_food = True
                    break
                
        
        # Controls while placing a furniture 
        if self.is_placing_food and self.selected_food is not None:
            if scroll_y:
                self.selected_food["rotation"] = (self.selected_food["rotation"] - scroll_y) % 4
            
            if mouse_indexes is not None:
                self.selected_food["indexes"] = list(mouse_indexes)
                self.selected_food["trigger_tile"] = [
                    mouse_indexes[0] + self.neighbors_tile_food_rotation[self.selected_food["rotation"]][0], 
                    mouse_indexes[1] + self.neighbors_tile_food_rotation[self.selected_food["rotation"]][1]
                ]
                
            self.selected_food["asset"] = self.selected_food_asset
            
            if not has_selected_food and left_clicked and mouse_indexes is not None:
                # Check valid position
                if get_from_dict(
                    self.level_data,
                    ["food", str(self.current_floor)],
                    None
                ) is None:
                    set_to_dict(
                        self.level_data,
                        ["food", str(self.current_floor)],
                        []
                    )
                    
                get_from_dict(
                    self.level_data,
                    ["food", str(self.current_floor)],
                    []
                ).append(self.selected_food)
                
                self.selected_food = None
                self.is_placing_food = False

            if right_clicked:
                self.selected_food = None
                self.is_placing_food = False
                
    def manage_throw_up_menu(self, all_events: list[pygame.Event]) -> None:
        key_pressed = pygame.key.get_pressed()
        left_clicked: bool = False
        right_clicked: bool = False
        scroll_y: int = 0
        mouse_pressed = pygame.mouse.get_pressed()
                    
        ctrl_pressed = key_pressed[pygame.K_LCTRL]
        
        mouse_indexes = self.current_mouse_indexes()
        screen_mouse_pos = self.screen_mouse_pos()
        
        for event in all_events:
            # if event.type == pygame.MOUSEWHEEL:
            #     attr_name: str = "room_width" if ctrl_pressed else "room_height"
            #     setattr(
            #         self,
            #         attr_name,
            #         max(3, getattr(self, attr_name, 0) + event.y)
            #     )
                
            if event.type == pygame.MOUSEBUTTONDOWN and mouse_pressed[0]:
                left_clicked = True
            if event.type == pygame.MOUSEBUTTONDOWN and mouse_pressed[2]:
                right_clicked = True
            if event.type == pygame.MOUSEWHEEL:
                scroll_y = event.y
            
        if Button.all_widgets["add_throw_up"].is_clicked() and not self.is_placing_throw_up_area:
            self.is_placing_throw_up_area = True
            self.selected_throw_up_area = {
                "indexes": [0, 0],
                "rotation": 0
            }
            left_clicked = False
        
        # Placing throw up area
        if (
            self.is_placing_throw_up_area 
            and self.selected_throw_up_area is not None 
            and mouse_indexes is not None
        ):
            self.selected_throw_up_area["indexes"] = list(mouse_indexes)
            
            # Rotating throw up area
            if scroll_y:
                self.selected_throw_up_area["rotation"] = (self.selected_throw_up_area["rotation"] + scroll_y) % 4
            
            # Place throw up area
            if left_clicked:
                if get_from_dict(self.level_data, ["throw_up", str(self.current_floor)], None) is None:
                    set_to_dict(self.level_data, ["throw_up", str(self.current_floor)], [])
                
                all_current_floor_throw_up: list[ThrowUpAreaData] = get_from_dict(
                    self.level_data, 
                    ["throw_up", str(self.current_floor)], 
                    []
                )
                
                if self.selected_throw_up_area not in all_current_floor_throw_up:
                    all_current_floor_throw_up.append(self.selected_throw_up_area)
                    
                self.selected_throw_up_area = None
                self.is_placing_throw_up_area = False
                left_clicked = False
                
            
        
        # Delete throw up area  
        if (right_clicked or Button.all_widgets["delete_throw_up"].is_clicked()) and self.is_placing_throw_up_area:
            
            all_current_floor_throw_up: list[ThrowUpAreaData] = get_from_dict(
                self.level_data, 
                ["throw_up", str(self.current_floor)], 
                []
            )
            
            if self.selected_throw_up_area in all_current_floor_throw_up:
                all_current_floor_throw_up.remove(self.selected_throw_up_area)

            self.is_placing_throw_up_area = False
            self.selected_throw_up_area = None
        
        # Select already placed throw up area
        if left_clicked and not self.is_placing_throw_up_area and mouse_indexes is not None:
            all_current_floor_throw_up: list[ThrowUpAreaData] = get_from_dict(
                self.level_data, 
                ["throw_up", str(self.current_floor)], 
                []
            )
            
            for throw_up_data in all_current_floor_throw_up:
                if throw_up_data["indexes"] == list(mouse_indexes):
                    self.selected_throw_up_area = throw_up_data
                    self.is_placing_throw_up_area = True
                    break
            
    def manage_room_menu(self, all_events: list[pygame.Event]) -> None:
        
        self.room_rectangle_selection.update(all_events)
        
        # key_pressed = pygame.key.get_pressed()
        left_clicked: bool = False
        right_clicked: bool = False
        mouse_pressed = pygame.mouse.get_pressed()
                    
        # ctrl_pressed = key_pressed[pygame.K_LCTRL]
        
        mouse_indexes = self.current_mouse_indexes()
        
        self.check_valid_room_placement()
        
        for event in all_events:
            # if event.type == pygame.MOUSEWHEEL:
            #     attr_name: str = "room_width" if ctrl_pressed else "room_height"
            #     setattr(
            #         self,
            #         attr_name,
            #         max(3, getattr(self, attr_name, 0) + event.y)
            #     )
                
            if event.type == pygame.MOUSEBUTTONDOWN and mouse_pressed[0]:
                left_clicked = True
            if event.type == pygame.MOUSEBUTTONDOWN and mouse_pressed[2]:
                right_clicked = True
                
        wall_and_floor_assets = [w for w in self.menu_layout["room"] if isinstance(w, SelectableAsset) and not isinstance(w, ToggleableAsset)]
        allowed_disguises_assets = [w for w in self.menu_layout["room"] if isinstance(w, ToggleableAsset)]
        
        # Asset selection (wall / floor) 
        for selectable_asset in wall_and_floor_assets:
            if selectable_asset.is_clicked() or (self.selected_room_wall is None or self.selected_room_floor is None):
                if selectable_asset.key.startswith("Walls"):
                    self.selected_room_wall = selectable_asset.key
                else:
                    self.selected_room_floor = os.path.sep.join(selectable_asset.key.split(os.path.sep)[:-1])
        
                if self.selected_room_id is not None:
                    room_obj: dict = get_from_dict(
                        self.level_data,
                        [   
                            "rooms",
                            str(self.current_floor),
                            self.selected_room_id   
                        ],
                        {}
                    )
                    
                    room_obj["wall_tile"] = self.selected_room_wall
                    room_obj["floor_tile"] = self.selected_room_floor
        
        # Manage allowed disguises in the room  
        for selectable_asset in allowed_disguises_assets:
            if selectable_asset.is_clicked():
                selectable_asset.toggle()
                self.room_allowed_disguises = [w.key for w in allowed_disguises_assets if w.toggled]
                if self.selected_room_id is not None:
                    room: RoomData = get_from_dict(
                        self.level_data,
                        [   
                            "rooms",
                            str(self.current_floor),
                            self.selected_room_id   
                        ],
                        None
                    )
                    
                    if room is not None:
                        room["allowed_disguises"] = self.room_allowed_disguises[:]

                break
            
        # Manage music trigger
        if Dropdown.all_widgets["room_music_trigger"].is_clicked and self.selected_room_id is not None:
            room: RoomData = get_from_dict(
                self.level_data,
                [   
                    "rooms",
                    str(self.current_floor),
                    self.selected_room_id   
                ],
                None
            )
            self.room_music_trigger = Dropdown.all_widgets["room_music_trigger"].selected_option
            room["music_trigger"] = self.room_music_trigger
        
        # Create room
        if Button.all_widgets["create_room"].is_clicked():
            self.is_placing_room = True
            self.selected_room_id = None
            
        # Delete room
        if Button.all_widgets["delete_room"].is_clicked() and self.selected_room_id is not None:
            self.delete_room(self.selected_room_id)
            self.selected_room_id = None
            self.is_placing_room = False

        # Cancel placing room
        if right_clicked and self.is_placing_room:
            self.is_placing_room = False

        # Room placed
        is_room_placed: bool = False
        if left_clicked and mouse_indexes is not None and self.is_placing_room and self.valid_room_placement:
            # print(self.level_data)
            
            room_id = generate_unique_id(
                sum(
                    (list(obj) for obj in self.level_data.get("rooms", {}).values()),
                    start=[]
                )
            )
            
            set_to_dict(
                self.level_data,
                [   
                    "rooms",
                    str(self.current_floor),
                    room_id   
                ],
                {
                    "indexes": mouse_indexes,
                    "wall_tile": self.selected_room_wall,
                    "floor_tile": self.selected_room_floor,
                    "floor": self.current_floor,
                    # "width": self.room_width,
                    # "height": self.room_height,
                    "width": self.room_rectangle_selection.width,
                    "height": self.room_rectangle_selection.height,
                    "allowed_disguises": self.room_allowed_disguises,
                    "music_trigger": self.room_music_trigger
                }
            )
            
            # print(self.level_data)
            
            self.selected_room_id = room_id
            
            self.is_placing_room = False
            is_room_placed = True
            
        # Room selection
        if left_clicked and mouse_indexes is not None and not is_room_placed and not self.is_placing_room:
            
            hovered_room_id = self.get_room_id_from_indexes(mouse_indexes, self.current_floor)
            
            if hovered_room_id is not None:
                room_obj: RoomData = get_from_dict(self.level_data, ["rooms",  str(self.current_floor), hovered_room_id], {})
                self.selected_room_id = hovered_room_id
                self.selected_room_floor = room_obj["floor_tile"]
                self.selected_room_wall = room_obj["wall_tile"]
                # self.room_width = room_obj["width"]
                # self.room_height = room_obj["height"]
                self.room_rectangle_selection.width = room_obj["width"]
                self.room_rectangle_selection.height = room_obj["height"]
                self.room_allowed_disguises = room_obj.get("allowed_disguises", [])
                self.room_music_trigger = room_obj.get("music_trigger", None)
                Dropdown.all_widgets["room_music_trigger"].selected_option = self.room_music_trigger
                # Update allowed disguises widgets
                for w in allowed_disguises_assets:
                    w.toggled = w.key in self.room_allowed_disguises
            else:
                self.selected_room_id = None
                
    def manage_exit_menu(self, all_events: list[pygame.Event]) -> None:
        # return
        self.exit_rectangle_selection.update(all_events)
        
        # key_pressed = pygame.key.get_pressed()
        left_clicked: bool = False
        right_clicked: bool = False
        mouse_pressed = pygame.mouse.get_pressed()
                    
        # ctrl_pressed = key_pressed[pygame.K_LCTRL]
        
        mouse_indexes = self.current_mouse_indexes()
        
        for event in all_events:
                
            if event.type == pygame.MOUSEBUTTONDOWN and mouse_pressed[0]:
                left_clicked = True
            if event.type == pygame.MOUSEBUTTONDOWN and mouse_pressed[2]:
                right_clicked = True
        
        # Create exit
        if Button.all_widgets["create_exit"].is_clicked():
            self.is_placing_exit = True
            self.selected_exit: ExitData = {
                "height": self.exit_rectangle_selection.width,
                "width": self.exit_rectangle_selection.height,
                "indexes": [0, 0]
            }
            
        # Delete exit
        if Button.all_widgets["delete_exit"].is_clicked() and self.selected_exit is not None:
            floor_exits: list[ExitData] = get_from_dict(
                self.level_data,
                [str(self.current_floor), "exit"],
                []
            )
            if self.selected_exit in floor_exits:
                floor_exits.remove(self.selected_exit)
                self.selected_exit = None
                
            self.is_placing_exit = False

        # Cancel placing exit
        if right_clicked and self.is_placing_exit:
            self.is_placing_exit = False
        
        # Update selected exit when placing it
        if self.is_placing_exit and self.selected_exit is not None and mouse_indexes is not None:
            self.selected_exit["indexes"] = list(mouse_indexes)
            self.selected_exit["width"] = self.exit_rectangle_selection.width
            self.selected_exit["height"] = self.exit_rectangle_selection.height

        # Exit placed
        is_exit_placed: bool = False
        if left_clicked and mouse_indexes is not None and self.is_placing_exit and self.selected_exit is not None:
            if get_from_dict(self.level_data, [str(self.current_floor), "exit"], None) is None:
                set_to_dict(
                    self.level_data,
                    [str(self.current_floor), "exit"],
                    []
                )
                
            floor_exits: list[ExitData] = get_from_dict(
                self.level_data,
                [str(self.current_floor), "exit"],
                []
            )
            
            if self.selected_exit not in floor_exits:
                floor_exits.append(self.selected_exit)
            
            self.is_placing_exit = False
            is_exit_placed = True
            
        # Room selection
        if left_clicked and mouse_indexes is not None and not is_exit_placed and not self.is_placing_exit:
            
            floor_exits: list[ExitData] = get_from_dict(
                self.level_data,
                [str(self.current_floor), "exit"],
                []
            )
            
            for exit_data in floor_exits:
                if (
                    (exit_data["indexes"][0] <= mouse_indexes[0] <= exit_data["indexes"][0] + exit_data["width"])
                    and
                    (exit_data["indexes"][1] <= mouse_indexes[1] <= exit_data["indexes"][1] + exit_data["height"])
                ):
                    self.selected_exit = exit_data
                    self.is_placing_exit = True
                    break
            
            # hovered_room_id = self.get_room_id_from_indexes(mouse_indexes, self.current_floor)
            
            # if hovered_room_id is not None:
            #     room_obj: RoomData = get_from_dict(self.level_data, ["rooms",  str(self.current_floor), hovered_room_id], {})
            #     self.selected_room_id = hovered_room_id
            #     self.selected_room_floor = room_obj["floor_tile"]
            #     self.selected_room_wall = room_obj["wall_tile"]
            #     # self.room_width = room_obj["width"]
            #     # self.room_height = room_obj["height"]
            #     self.room_rectangle_selection.width = room_obj["width"]
            #     self.room_rectangle_selection.height = room_obj["height"]
            #     self.room_allowed_disguises = room_obj.get("allowed_disguises", [])
            #     self.room_music_trigger = room_obj.get("music_trigger", None)
            #     Dropdown.all_widgets["room_music_trigger"].selected_option = self.room_music_trigger
            #     # Update allowed disguises widgets
            #     for w in allowed_disguises_assets:
            #         w.toggled = w.key in self.room_allowed_disguises
            # else:
            #     self.selected_room_id = None
                
    def check_valid_room_placement(self) -> None:
        
        self.valid_room_placement = True
        
        mouse_indexes = self.current_mouse_indexes()
        
        if not self.is_placing_room or mouse_indexes is None:
            self.valid_room_placement = False
            return
        
        # current_rect = pygame.Rect(*mouse_indexes, self.room_width, self.room_height)
        current_rect = pygame.Rect(
            *mouse_indexes, 
            self.room_rectangle_selection.width, 
            self.room_rectangle_selection.height
        )
        
        for room_obj in get_from_dict(self.level_data, ["rooms", str(self.current_floor)], {}).values():
            indexes: tuple[int, int] = room_obj["indexes"]
            start_x, start_y = indexes
            room_rect = pygame.Rect(start_x + 1, start_y + 1, room_obj["width"] - 2, room_obj["height"] - 2)
            if current_rect.colliderect(room_rect):
                self.valid_room_placement = False
                return
    
    def get_room_id_from_indexes(self, indexes: tuple[int, int] | None, floor: int) -> str | None:
        if indexes is None: return None
        
        for room_id, room_obj in get_from_dict(self.level_data, ["rooms", str(floor)], {}).items():
            start_x, start_y = room_obj["indexes"]
            end_x, end_y = start_x + room_obj["width"], start_y + room_obj["height"]
            
            if (start_x < indexes[0] < end_x - 1) and (start_y < indexes[1] < end_y - 1):
                return room_id
            
        return None
                       
    def delete_room(self, room_id: str) -> None:
        for rooms in self.level_data["rooms"].values():
            if room_id in rooms:
                # Delete associated elements (doors, furnitures, npcs, npc paths)
                del rooms[room_id]
                
    
    def manage_furniture_menu(self, all_events: list[pygame.Event]) -> None:
        key_pressed = pygame.key.get_pressed()
        left_clicked: bool = False
        right_clicked: bool = False
        scroll_y: int = 0
        mouse_pressed = pygame.mouse.get_pressed()
                    
        ctrl_pressed = key_pressed[pygame.K_LCTRL]
        
        mouse_indexes = self.current_mouse_indexes()
        screen_mouse_pos = self.screen_mouse_pos()
        
        for event in all_events:
            # if event.type == pygame.MOUSEWHEEL:
            #     attr_name: str = "room_width" if ctrl_pressed else "room_height"
            #     setattr(
            #         self,
            #         attr_name,
            #         max(3, getattr(self, attr_name, 0) + event.y)
            #     )
                
            if event.type == pygame.MOUSEBUTTONDOWN and mouse_pressed[0]:
                left_clicked = True
            if event.type == pygame.MOUSEBUTTONDOWN and mouse_pressed[2]:
                right_clicked = True
            if event.type == pygame.MOUSEWHEEL:
                scroll_y = event.y
                
        # Asset selection    
        for selectable_asset in (w for w in self.menu_layout["furniture"] if isinstance(w, SelectableAsset)):
            if selectable_asset.is_clicked() or (self.selected_furniture_asset is None):
                self.selected_furniture_asset = selectable_asset.key
                
                self.selected_furniture = {
                    "indexes": (0, 0),
                    "asset": self.selected_furniture_asset,
                    "rotation": 0,
                    "body_see_through": False,
                    "player_see_through": False
                }
                
                self.is_placing_furniture = True

            
        has_selected_furniture: bool = False
        # Furniture selection
        if left_clicked and not self.is_placing_furniture and screen_mouse_pos is not None:
            all_furnitures: list[FurnitureData] = get_from_dict(self.level_data, ["furnitures", str(self.current_floor)], [])
            for furniture in all_furnitures:
                surf: pygame.Surface = pygame.transform.rotate(
                        get_from_dict(
                        self.assets, 
                        furniture["asset"].split(os.path.sep), 
                        pygame.Surface((TILE_SIZE, TILE_SIZE))
                    ),
                    furniture["rotation"] * 90
                )

                rect = surf.get_rect(topleft=(furniture["indexes"][0] * TILE_SIZE, furniture["indexes"][1] * TILE_SIZE))
                # print(rect, screen_mouse_pos, rect.collidepoint(screen_mouse_pos))
                if rect.collidepoint(screen_mouse_pos):
                    all_furnitures.remove(furniture)
                    self.selected_furniture = furniture
                    self.selected_furniture_asset = furniture["asset"]
                    self.selected_furniture_body_see_through = furniture.get("body_see_through", False)
                    self.selected_furniture_player_see_through = furniture.get("player_see_through", False)
                    # Update checkbox
                    Checkbox.all_widgets["body_see_through"].value = self.selected_furniture_body_see_through
                    Checkbox.all_widgets["player_see_through"].value = self.selected_furniture_player_see_through
                    
                    self.is_placing_furniture = True
                    has_selected_furniture = True
                    break
                
            left_clicked = False
        
        for checkbox_option in ["body_see_through", "player_see_through"]:
            if Checkbox.all_widgets[checkbox_option].clicked:
                setattr(self, "selected_furniture_" + checkbox_option, Checkbox.all_widgets[checkbox_option].value)
                if self.selected_furniture is not None:
                    self.selected_furniture[checkbox_option] = Checkbox.all_widgets[checkbox_option].value
        
        # Controls while placing a furniture 
        if self.is_placing_furniture and self.selected_furniture is not None:
            if scroll_y:
                self.selected_furniture["rotation"] = (self.selected_furniture["rotation"] - scroll_y) % 4
                
            if mouse_indexes is not None:
                self.selected_furniture["indexes"] = mouse_indexes
                
            self.selected_furniture["asset"] = self.selected_furniture_asset
            
            if not has_selected_furniture and left_clicked and mouse_indexes is not None:
                # Check valid postition
                if get_from_dict(
                    self.level_data,
                    ["furnitures", str(self.current_floor)],
                    None
                ) is None:
                    set_to_dict(
                        self.level_data,
                        ["furnitures", str(self.current_floor)],
                        []
                    )
                    
                get_from_dict(
                    self.level_data,
                    ["furnitures", str(self.current_floor)],
                    []
                ).append(self.selected_furniture)
                
                self.selected_furniture = None
                self.is_placing_furniture = False

            if right_clicked:
                self.selected_furniture = None
                self.is_placing_furniture = False
                
    def manage_door_menu(self, all_events: list[pygame.Event]) -> None:
        key_pressed = pygame.key.get_pressed()
        left_clicked: bool = False
        right_clicked: bool = False
        scroll_y: int = 0
        mouse_pressed = pygame.mouse.get_pressed()
                    
        ctrl_pressed = key_pressed[pygame.K_LCTRL]
        
        mouse_indexes = self.current_mouse_indexes()
        screen_mouse_pos = self.screen_mouse_pos()
        
        for event in all_events:
            # if event.type == pygame.MOUSEWHEEL:
            #     attr_name: str = "room_width" if ctrl_pressed else "room_height"
            #     setattr(
            #         self,
            #         attr_name,
            #         max(3, getattr(self, attr_name, 0) + event.y)
            #     )
                
            if event.type == pygame.MOUSEBUTTONDOWN and mouse_pressed[0]:
                left_clicked = True
            if event.type == pygame.MOUSEBUTTONDOWN and mouse_pressed[2]:
                right_clicked = True
            if event.type == pygame.MOUSEWHEEL:
                scroll_y = event.y
                
        # Asset selection    
        for selectable_asset in (w for w in self.menu_layout["door"] if isinstance(w, SelectableAsset)):
            if selectable_asset.is_clicked() or (self.selected_door_asset is None):
                self.selected_door_asset = selectable_asset.key
                
                self.selected_door = {
                    "indexes": (0, 0),
                    "asset": self.selected_door_asset,
                    "rotation": 0
                }
                
                self.is_placing_door = True
            
        has_selected_door: bool = False
        
        # Door selection
        if left_clicked and not self.is_placing_door and screen_mouse_pos is not None:
            all_doors: list[dict] = get_from_dict(self.level_data, ["doors", str(self.current_floor)], [])
            for door in all_doors:
                surf: pygame.Surface = pygame.transform.rotate(
                    pygame.Surface((TILE_SIZE, TILE_SIZE * 2)), 
                    door["rotation"] * 90
                )

                rect = surf.get_rect(topleft=(door["indexes"][0] * TILE_SIZE, door["indexes"][1] * TILE_SIZE))
                # print(rect, screen_mouse_pos, rect.collidepoint(screen_mouse_pos))
                if rect.collidepoint(screen_mouse_pos):
                    all_doors.remove(door)
                    self.selected_door = door
                    self.selected_door_asset = door["asset"]
                    self.is_placing_door = True
                    has_selected_door = True
                    break
                
        
        # Controls while placing a door 
        if self.is_placing_door and self.selected_door is not None:
            if scroll_y:
                self.selected_door["rotation"] = (self.selected_door["rotation"] - scroll_y) % 2
                
            if mouse_indexes is not None:
                self.selected_door["indexes"] = mouse_indexes
                
            self.selected_door["asset"] = self.selected_door_asset
            
            if not has_selected_door and left_clicked and mouse_indexes is not None:
                
                is_vertical: bool = (self.selected_door["rotation"] % 2) == 1
                
                door_tiles: list[tuple[int, int]] = [
                    mouse_indexes,
                    (mouse_indexes[0] + (not is_vertical), mouse_indexes[1] + is_vertical)
                ]            
                
                if is_vertical:
                    neighbors_tiles: list[tuple[int, int]] = [
                        (door_tiles[0][0] - 1, door_tiles[0][1]), # LEFT SIDE
                        (door_tiles[0][0] - 1, door_tiles[0][1] + 1),
                        
                        (door_tiles[0][0] + 1, door_tiles[0][1]), # RIGHT SIDE
                        (door_tiles[0][0] + 1, door_tiles[0][1] + 1),
                    ]
                else:
                    neighbors_tiles: list[tuple[int, int]] = [
                        (door_tiles[0][0], door_tiles[0][1] - 1), # TOP SIDE
                        (door_tiles[0][0] + 1, door_tiles[0][1] - 1),
                        
                        (door_tiles[0][0], door_tiles[0][1] + 1), # BOTTOM SIDE
                        (door_tiles[0][0] + 1, door_tiles[0][1] + 1),
                    ]
                
                # Check if door is between two different rooms
                neighbors_rooms: list[str] = [
                    self.get_room_id_from_indexes(indexes, self.current_floor)
                    for indexes in neighbors_tiles
                ]
                
                # print(door_tiles, neighbors_rooms, neighbors_tiles, sep="\n\n")
                
                if not all(neighbors_rooms): return # Door goes to void / wall
                
                if neighbors_rooms[0] == neighbors_rooms[3]: return # Door inside a room
                
                if not (                                             
                    (neighbors_rooms[0] == neighbors_rooms[1]) 
                    and (neighbors_rooms[2] == neighbors_rooms[3])
                ): 
                    return # One side have 2 different room
                
                # Check door overlapping
                for door in get_from_dict(self.level_data, ["doors", str(self.current_floor)], []):
                    if any(tile in door["door_tiles"] for tile in door_tiles):
                        return
                
                self.selected_door["door_tiles"] = door_tiles
                self.selected_door["neighbors_tiles"] = neighbors_tiles
                self.selected_door["neighbors_rooms"] = list(set(neighbors_rooms))
                
                if get_from_dict(
                    self.level_data,
                    ["doors", str(self.current_floor)],
                    None
                ) is None:
                    set_to_dict(
                        self.level_data,
                        ["doors", str(self.current_floor)],
                        []
                    )
                    
                get_from_dict(
                    self.level_data,
                    ["doors", str(self.current_floor)],
                    []
                ).append(self.selected_door)
                
                self.selected_door = None
                self.is_placing_door = False

            if right_clicked:
                self.selected_door = None
                self.is_placing_door = False
    
    def manage_npc_path_menu(self, all_events: list[pygame.Event]) -> None:
        key_pressed = pygame.key.get_pressed()
        left_clicked: bool = False
        right_clicked: bool = False
        scroll_y: int = 0
        mouse_pressed = pygame.mouse.get_pressed()
                    
        ctrl_pressed = key_pressed[pygame.K_LCTRL]
        
        mouse_indexes = self.current_mouse_indexes()
        screen_mouse_pos = self.screen_mouse_pos()
        
        
        for event in all_events:
                
            if event.type == pygame.MOUSEBUTTONDOWN and mouse_pressed[0]:
                left_clicked = True
            if event.type == pygame.MOUSEBUTTONDOWN and mouse_pressed[2]:
                right_clicked = True
            if event.type == pygame.MOUSEWHEEL:
                scroll_y = event.y
                
        # Select placed NPC
        if left_clicked and screen_mouse_pos is not None and not self.is_placing_npc_path:
            all_npcs: list[dict] = get_from_dict(
                self.level_data,
                ["npc", str(self.current_floor)],
                []
            )
            
            for npc in all_npcs[:]:
                
                npc_position: tuple[int, int] = npc["position"]
                
                if (
                    ((npc_position[0] - TILE_SIZE // 2) < screen_mouse_pos[0] < (npc_position[0] + TILE_SIZE // 2))
                    and ((npc_position[1] - TILE_SIZE // 2) < screen_mouse_pos[1] < (npc_position[1] + TILE_SIZE // 2))
                ):  
                    
                    self.selected_pathed_npc = npc
                    left_clicked = False
                    break
        
        # Create path for selected npc
        if self.selected_pathed_npc and Button.all_widgets["add_path"].is_clicked():
            self.selected_npc_path = {
                "action_type": NPCActionType.wait,
                "time": 0,
                "position": [0, 0],
                "rotation": 0
            }
            
            self.is_placing_npc_path = True
            
        # Selected placed path
        if left_clicked and (not self.is_placing_npc_path) and (self.selected_pathed_npc is not None) and (mouse_indexes is not None):
            for path in self.selected_pathed_npc.get("path", [])[::-1]:
                if [int(path["position"][0] / TILE_SIZE), int(path["position"][1] / TILE_SIZE)] == list(mouse_indexes):
                    self.is_placing_npc_path = True
                    self.selected_npc_path = path
                    left_clicked = False
                    break
        
        # Is placing path
        if self.is_placing_npc_path and self.selected_npc_path:
            if screen_mouse_pos is not None:
                self.selected_npc_path["position"] = list(screen_mouse_pos)
            # Adjusting action time
            if ctrl_pressed and scroll_y:
                self.selected_npc_path["time"] = max(0, self.selected_npc_path["time"] + scroll_y * FPS)
            
            # Adjust rotation
            elif scroll_y:
                self.selected_npc_path["rotation"] = (self.selected_npc_path["rotation"] + 90) % 360
                
            # Placing path
            if left_clicked and screen_mouse_pos:
                if self.selected_pathed_npc.get("path", None) is None:
                    self.selected_pathed_npc["path"] = []
                    
                # Check if it is clicked on a food item
                all_foods: list[FoodData] = get_from_dict(self.level_data, ["food", str(self.current_floor)], [])
                for food in all_foods:
                    if list(mouse_indexes) == food["indexes"]:
                        self.selected_npc_path["action_type"] = NPCActionType.food_interaction 
                        break
                else:
                    self.selected_npc_path["action_type"] = NPCActionType.wait
                
                if self.selected_npc_path not in self.selected_pathed_npc["path"]:
                    self.selected_pathed_npc["path"].append(self.selected_npc_path)
                    
                self.selected_npc_path = None
                self.is_placing_npc_path = False
                left_clicked = False
            
            # Remove npc path
            if (right_clicked and self.is_placing_npc_path) or Button.all_widgets["delete_path"].is_clicked():
                
                if (self.selected_pathed_npc.get("path", None) is not None) and self.selected_npc_path in self.selected_pathed_npc["path"]:
                    self.selected_pathed_npc["path"].remove(self.selected_npc_path)
                
                self.is_placing_npc_path = False
                self.selected_npc_path = None
                
    def manage_npc_menu(self, all_events: list[pygame.Event]) -> None:
        key_pressed = pygame.key.get_pressed()
        left_clicked: bool = False
        right_clicked: bool = False
        scroll_y: int = 0
        mouse_pressed = pygame.mouse.get_pressed()
                    
        ctrl_pressed = key_pressed[pygame.K_LCTRL]
        
        mouse_indexes = self.current_mouse_indexes()
        screen_mouse_pos = self.screen_mouse_pos()
        
        has_placed_npc: bool = False
        
        for event in all_events:
                
            if event.type == pygame.MOUSEBUTTONDOWN and mouse_pressed[0]:
                left_clicked = True
            if event.type == pygame.MOUSEBUTTONDOWN and mouse_pressed[2]:
                right_clicked = True
            if event.type == pygame.MOUSEWHEEL:
                scroll_y = event.y
                
        # Asset selection
        for selectable_asset in (w for w in self.menu_layout["npc"] if isinstance(w, SelectableAsset)):
            if selectable_asset.is_clicked() or (self.selected_npc_type is None or self.selected_npc_disguise is None):
                if selectable_asset.key.startswith("Characters"):
                    self.selected_npc_type = os.path.sep.join(selectable_asset.key.split(os.path.sep)[:-1])
                    if self.selected_npc is not None:
                        self.selected_npc["type"] = self.selected_npc_type
                        
                elif selectable_asset.key.startswith("Disguise"):
                    self.selected_npc_disguise = os.path.sep.join(selectable_asset.key.split(os.path.sep)[:-1])
                    if self.selected_npc is not None:
                        self.selected_npc["disguise"] = self.selected_npc_disguise
                
                if self.selected_npc is None:
                    self.selected_npc = {
                        "position": (0, 0),
                        "type": self.selected_npc_type,
                        "disguise": self.selected_npc_disguise,
                        "is_target": False,
                        "is_guard": False,
                        "is_player": False,
                        "check_trespass": False,
                        "rotation": 0
                    }
                
                
                self.is_placing_npc = True
        
        
        if self.selected_npc is not None:
            for param in ["is_target", "is_guard", "is_player", "check_trespass"]:
                widget: Checkbox = Checkbox.all_widgets[param]
                
                if widget.clicked:
                    self.selected_npc[param] = widget.value
                    
            if Dropdown.all_widgets["npc_music_trigger"].is_clicked:
                self.selected_npc["music_trigger"] = Dropdown.all_widgets["npc_music_trigger"].selected_option
            
       
        # Placing NPC
        if self.is_placing_npc and (screen_mouse_pos is not None) and (self.selected_npc is not None):
            
            self.selected_npc["position"] = screen_mouse_pos
            
            # Rotate NPC
            if scroll_y:
                self.selected_npc["rotation"] = (self.selected_npc["rotation"] + scroll_y) % 4
            
            # Place NPC
            if left_clicked:
            
                if get_from_dict(
                    self.level_data,
                    ["npc", str(self.current_floor)],
                    None
                ) is None:
                    set_to_dict(
                        self.level_data,
                        ["npc", str(self.current_floor)],
                        []
                    )
                
                get_from_dict(
                    self.level_data,
                    ["npc", str(self.current_floor)],
                    []
                ).append(self.selected_npc)
                
                self.is_placing_npc = False
                has_placed_npc = True
        
        if right_clicked and self.is_placing_npc:
            self.is_placing_npc = False
            self.selected_npc = None
        
        # Select placed NPC
        if left_clicked and not has_placed_npc and not self.is_placing_npc and screen_mouse_pos is not None:
            all_npcs: list[NPCData] = get_from_dict(
                self.level_data,
                ["npc", str(self.current_floor)],
                []
            )
            
            for npc in all_npcs:
                
                npc_position: tuple[int, int] = npc["position"]
                
                if (
                    ((npc_position[0] - TILE_SIZE // 2) < screen_mouse_pos[0] < (npc_position[0] + TILE_SIZE // 2))
                    and ((npc_position[1] - TILE_SIZE // 2) < screen_mouse_pos[1] < (npc_position[1] + TILE_SIZE // 2))
                ):  
                    Checkbox.all_widgets["is_target"].value = npc.get("is_target", False)
                    Checkbox.all_widgets["is_guard"].value = npc.get("is_guard", False)
                    Checkbox.all_widgets["is_player"].value = npc.get("is_player", False)
                    Checkbox.all_widgets["check_trespass"].value = npc.get("check_trespass", False)
                    Dropdown.all_widgets["npc_music_trigger"].selected_option = npc.get("music_trigger", None)
                    
                    self.selected_npc = npc
                    self.is_placing_npc = True
                    all_npcs.remove(self.selected_npc)
                    break
            else:
                self.selected_npc = None
                    
    
    def run(self) -> None:
        
        while self.run_loop:
            
            all_events: list[pygame.Event] = pygame.event.get()
            
            key_pressed = pygame.key.get_pressed()
            
            for event in all_events:
                if event.type == pygame.QUIT or ((event.type == pygame.KEYDOWN) and (event.key == pygame.K_ESCAPE)):
                    self.run_loop = False
            
            # Camera controls
            if TextField.active_field() is None:
                camera_speed: int = 6 if key_pressed[pygame.K_LSHIFT] else 3
                if key_pressed[pygame.K_q]:
                    self.camera.x += -camera_speed
                elif key_pressed[pygame.K_d]:
                    self.camera.x += camera_speed
                    
                if key_pressed[pygame.K_z]:
                    self.camera.y += -camera_speed
                elif key_pressed[pygame.K_s]:
                    self.camera.y += camera_speed
                
            self.menu_control.update()
            self.manage_button()
            self.manage_menu(all_events)
                    
            # Draw logic
            self.window.fill(BACKGROUND_COLOR)
            
            self.draw()
            
            
            pygame.display.update()
            self.clock.tick(FPS)
                    
        pygame.quit()
        
    @property
    def screen_size(self) -> tuple[int, int]:
        return self.window.get_size()
        
    @property
    def screen_width(self) -> int:
        return self.screen_size[0]
    
    @property
    def screen_height(self) -> int:
        return self.screen_size[1]
    
    @property
    def render_screen_width(self) -> int:
        return self.screen_width - (LEFT_SIDEBAR_MENU_WIDTH + RIGTH_SIDEBAR_MENU_WIDTH)
        
    @property
    def render_screen_height(self) -> int:
        return self.screen_height
    
    @property
    def current_mode(self) -> str:
        return self.menu_control.selected_values[0]