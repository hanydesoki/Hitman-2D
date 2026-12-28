from typing import TYPE_CHECKING

import pygame

from .settings import TILE_SIZE


if TYPE_CHECKING:
    from .level_creator import LevelCreator


class RectangleSelection:
    
    def __init__(
        self, 
        level_creator: LevelCreator, 
        initial_width: int = 3, 
        initial_height: int = 3,
        min_width: int = 3,
        min_height: int = 3
    ):
        self.level_creator = level_creator
        
        self.width = initial_width
        self.height = initial_height
        
        self.min_width = min_width
        self.min_height = min_height
        
        self.pos = (0, 0)
        
    def update(self, all_events: list[pygame.Event]) -> None:
        key_pressed = pygame.key.get_pressed()
                    
        ctrl_pressed = key_pressed[pygame.K_LCTRL]
        
        for event in all_events:
            if event.type == pygame.MOUSEWHEEL:
                attr_name: str = "width" if ctrl_pressed else "height"
                setattr(
                    self,
                    attr_name,
                    max(
                        getattr(self, f"min_{attr_name}", 1), 
                        getattr(self, attr_name, 0) + event.y
                    )
                )      
        
    def get_rect(self) -> tuple[int, int, int, int] | None:
        mouse_indexes = self.level_creator.current_mouse_indexes()
        if mouse_indexes is None: return None
        return (
            mouse_indexes[0] * TILE_SIZE, 
            mouse_indexes[1] * TILE_SIZE, 
            self.width * TILE_SIZE, 
            self.height * TILE_SIZE
        )
    
    def get_draw_rect(self) -> tuple[int, int, int, int] | None:
        rect = self.get_rect()
        if rect is None: return None
        
        return (
            *self.level_creator.convert_game_pos(
                self.level_creator.camera.convert_pos(
                    (rect[0], rect[1])
                )
            ),
            rect[2],
            rect[3]
        )
                
        