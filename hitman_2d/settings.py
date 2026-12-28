import os
from typing import TypedDict, NotRequired
from enum import Enum

SCREEN_SIZE = (0, 0)
# SCREEN_SIZE = (800, 600)
SCREEN_WIDTH, SCREEN_HEIGHT = SCREEN_SIZE

FPS = 60


# LEVEL_CREATOR 
LEFT_SIDEBAR_MENU_WIDTH = 300
# RIGTH_SIDEBAR_MENU_WIDTH = 200
RIGTH_SIDEBAR_MENU_WIDTH = 0
BACKGROUND_COLOR = (50, 50, 50)
SIDEBAR_BACKGROUND_COLOR = (100, 100, 100)

TILE_SIZE = 40

TRACK_LIST = [
    (filename, ".".join(filename.split(".")[:-1]).replace("_", " "))
    for filename in os.listdir("Tracks")
]


MENU_LAYOUT: dict[str, dict[str, dict]] = {
    "room": {
        "create_room": {
            "type": "button",
            "label": "+ Create Room",
            "text": ""
        },
        "delete_room": {
            "type": "button",
            "label": "-  Delete Room",
            "text": ""
        },
        "room_walls": {
            "type": "assets",
            "label": "Walls",
            "path": ["Walls"]
        },
        "room_floor": {
            "type": "assets",
            "label": "Floor",
            "path": ["Floor_Tiles"]
        },
        "allowed_disguises": {
            "type": "assets",
            "toggleable": True,
            "label": "Allowed disguises",
            "path": ["Disguises"],
            "filter": {
                "type": "equal",
                "value": "torso"
            }
        },
        "room_music_trigger": {
            "type": "dropdown",
            "options": TRACK_LIST,
            "label": "Music Trigger",
            "none_option": "No Music", 
        },
        

    },
    "tiles": {},
    
    "furniture": {
        # "create_furniture": {
        #     "type": "button",
        #     "label": "+ Create Furniture",
        #     "text": ""
        # },
        # "delete_furniture": {
        #     "type": "button",
        #     "label": "-  Delete Furniture",
        #     "text": ""
        # },
        "decoration": {
            "type": "assets",
            "label": "Decorations",
            "path": ["Furnitures", "Decorations"]
        },
        "containers": {
            "type": "assets",
            "label": "Containers",
            "path": ["Furnitures", "Containers"]
        },
        "body_see_through": {
            "type": "checkbox",
            "label": "Body see through",
            "default_value": False
        },
        "player_see_through": {
            "type": "checkbox",
            "label": "Player see through",
            "default_value": False
        }
    },
    "food": {
        "interactible_food": {
            "type": "assets",
            "label": "Food",
            "path": ["Food"]
        }
    },
    "door": {
        "door_assets": {
            "type": "assets",
            "label": "Doors",
            "path": ["Doors"]
        }
    },
    "player": {},
    "npc": {
        "npc_disguises": {
            "type": "assets",
            "label": "Disguise",
            "path": ["Disguises"],
            "filter": {
                "type": "equal",
                "value": "torso"
            }
        },
        "npc_character": {
            "type": "assets",
            "label": "Character",
            "path": ["Characters"],
            "filter": {
                "type": "equal",
                "value": "face"
            }
        },
        
        "is_target": {
            "type": "checkbox",
            "label": "Is target",
            "default_value": False
        },
       
       "is_player": {
            "type": "checkbox",
            "label": "Is player",
            "default_value": False
        },
       
       "is_guard": {
            "type": "checkbox",
            "label": "Is guard",
            "default_value": False
        },
       
       "check_trespass": {
            "type": "checkbox",
            "label": "Check trespassing",
            "default_value": False
        },
       "npc_music_trigger": {
            "type": "dropdown",
            "options": TRACK_LIST,
            "label": "Music Trigger",
            "none_option": "No Music", 
        }, 
    },
    "npc_path": {
        "add_path": {
            "type": "button",
            "label": "+ Add Path",
            "text": ""
        },
        "delete_path": {
            "type": "button",
            "label": "- Delete Path",
            "text": ""
        }
    },
    "throw_up_location": {
        "add_throw_up": {
            "type": "button",
            "label": "+ Add Throw Up Spot",
            "text": ""
        },
        "delete_throw_up": {
            "type": "button",
            "label": "- Delete Throw Up Spot",
            "text": ""
        }
    },
    "exit": {
        "create_exit": {
            "type": "button",
            "label": "+ Add Exit Area",
            "text": ""
        },
        "delete_exit": {
            "type": "button",
            "label": "- Delete Exit Area",
            "text": ""
        }
    }
}

MUSIC_PARAMS = {
    "hostile_musics": {
        "Action_in_Paris.ogg",
        "Rocky_Mountains.ogg",
        "Trouble_in_Vegas.ogg",
        "The_Hacienda_Dispute.ogg"
    }
}


class NPCActionType(int, Enum):
    wait = 0
    food_interaction = 1
    smoke = 2
    throw_up = 3


class RoomData(TypedDict):
    indexes: list[int, int]
    wall_tile: str
    floor_tile: str
    floor: int
    width: int
    height: int
    room_id: str
    allowed_disguises: NotRequired[list[str]]
    music_trigger: NotRequired[str]
    
class ExitData(TypedDict):
    indexes: list[int, int]
    width: int
    height: int
    
class FurnitureData(TypedDict):
    indexes: list[int, int]
    asset: str
    rotation: int
    player_see_through: NotRequired[bool]
    body_see_through: NotRequired[bool]


class DoorData(TypedDict):
    indexes: list[int, int]
    asset: str
    rotation: int
    door_tiles: list[list[int, int]]
    neighbors_tiles: list[list[int, int]]
    neighbors_rooms: list[str, str]

class NPCData(TypedDict):
    position: list[int, int]
    type: str
    disguise: str
    rotation: int
    is_target: NotRequired[bool]
    is_player: NotRequired[bool]
    is_guard: NotRequired[bool]
    check_trespass: NotRequired[bool]
    path: list[NPCPathData]
    music_trigger: NotRequired[str]
    
class FoodData(TypedDict):
    indexes: list[int, int]
    asset: str
    rotation: int
    trigger_tile: list[int, int]
    
class NPCPathData(TypedDict):
    action_type: NPCActionType
    time: int
    position: list[int, int]
    rotation: int
    metadata: NotRequired[dict]
    
class ThrowUpAreaData(TypedDict):
    indexes: list[int, int]
    rotation: int

class LevelData(TypedDict):
    rooms: dict[str, dict[str, RoomData]]
    doors: dict[str, list[DoorData]]
    furnitures: dict[str, list[FurnitureData]]
    npc: dict[str, list[NPCData]]
    food: dict[str, list[FoodData]]
    throw_up: dict[str, list[ThrowUpAreaData]]
    exit: dict[str, list[ExitData]]
    

    