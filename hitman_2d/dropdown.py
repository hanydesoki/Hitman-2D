from typing import Generator

import pygame


class Dropdown:
    
    all_widgets: dict[str, "Dropdown"] = {}
    
    def __init__(
        self,
        x: int, 
        y: int, 
        key: str, 
        options: list[str | tuple[str, str]],
        none_option: str | None = None,
        selected_option: str | None = None,
        label: str | None = None,
    ):
        self.x = x
        self.y = y
        self.key = key
        self.label = self.key if label is None else label
        self.options = [(opt, opt) if isinstance(opt, str) else opt for opt in options]
        
        if none_option is not None:
            self.options = [(None, none_option)] + self.options
        
        self.none_option = none_option
        
        self.selected_option: str | None = self.options[0][0] if selected_option is None else selected_option
        
        self.active: bool = False
        
        self.font = pygame.font.SysFont("Arial", 7)
        
        self.options_surf: dict[str | None, pygame.Surface] = {}
        
        self.widget_width: int = 0
        self.widget_height: int = 0
        
        for option_key, option_text in self.options:
            base_surf = self.font.render(option_text, True, "black")
            self.options_surf[option_key] = base_surf
            self.widget_width = max(self.widget_width, base_surf.get_width())
            self.widget_height = max(self.widget_height, base_surf.get_height())
        
        self.widget_width += 10
        self.widget_height += 10
        
        for option_key, option_surf in self.options_surf.items():
            new_surf = pygame.Surface((self.widget_width, self.widget_height))
            new_surf.fill("white")
            new_surf.blit(
                option_surf,
                (
                    5,
                    int(self.widget_height // 2) - int(option_surf.get_height() // 2)
                )
            )
            
            self.options_surf[option_key] = new_surf
            
        self.rect = self.options_surf[self.selected_option].get_rect(topleft=(self.x, self.y))
        
        self.is_clicked: bool = False
        
        self.all_widgets[self.key] = self
            
    def draw(self) -> None:
        
        window = pygame.display.get_surface()
        
        window.blit(
            self.options_surf[self.selected_option], 
            self.rect
        )
        
        if self.active:
            top = self.rect.bottom
            for option_key, _ in self.not_selected_options():
                option_surf = self.options_surf[option_key]
                window.blit(option_surf, (self.x, top))
                top += option_surf.get_height()
        
    def not_selected_options(self) -> Generator[tuple[str, str], None, None]:
        for option in self.options:
            if option[0] != self.selected_option:
                yield option
        
    def update(self) -> None:
        mouse_pos = pygame.mouse.get_pos()
        
        self.is_clicked = False
        
        if pygame.mouse.get_just_released()[0]:
            if self.rect.collidepoint(*mouse_pos):
                self.active = not self.active
            elif self.active:
                top = self.rect.bottom
                for option_key, _ in self.not_selected_options():
                    option_surf = self.options_surf[option_key]
                    option_rect = option_surf.get_rect(topleft=(self.x, top))
                    
                    if option_rect.collidepoint(*mouse_pos):
                        self.selected_option = option_key
                        self.is_clicked = True
                        break
                    
                    top += option_rect.height
                    
                self.active = False
            
                
                    
                
            
        
        
        
        
        