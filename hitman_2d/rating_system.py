from typing import TYPE_CHECKING, TypedDict
from enum import Enum

import pygame

if TYPE_CHECKING:
    from .game import Game
    

class RatingGrade(TypedDict):
    name: str
    display: str
    max_point: int
    

class RatingEvent(TypedDict):
    name: str
    display: str
    score: int
    
class EventName(str, Enum):
    illegal_action = "illegal_action"
    body_found = "body_found"
    pacification = "pacification"
    body_hidden = "body_hidden"
    innocent_kill = "innocent_kill"
    trespassing = "trespassing"
    

class RatingSystem:
    
    ratings: list[RatingGrade] = [
        {
            "name": "silent_assassin",
            "display": "Silent Assassin",
            "max_point": 9
        },
        {
            "name": "professional",
            "display": "Professional",
            "max_point": 14
        },
        {
            "name": "hired_killer",
            "display": "Hired Killer",
            "max_point": 18
        },
        {
            "name": "murderer",
            "display": "Murderer",
            "max_point": 23
        },
        {
            "name": "psycopath",
            "display": "Psycopath",
            "max_point": 50
        },
    ]
    ratings.sort(key=lambda r: r["max_point"])
    
    max_rating_score: int = ratings[-1]["max_point"]
    
    rating_event_points: dict[EventName, RatingEvent] = {
        EventName.illegal_action: {
            "name": EventName.illegal_action,
            "display": "Caught Red Handed",
            "score": 15
        },
        EventName.body_found: {
            "name": EventName.body_found,
            "display": "Body Found",
            "score": 8
        },
        EventName.pacification: {
            "name": EventName.pacification,
            "display": "Pacification",
            "score": 3
        },
        EventName.body_hidden: {
            "name": EventName.body_hidden,
            "display": "Body Hidden",
            "score": -2
        },
        EventName.innocent_kill: {
           "name": EventName.innocent_kill,
           "display": "Innocent Kill",
           "score": 9
        },
        EventName.trespassing: {
            "name": EventName.trespassing,
            "display": "Caught Trespassing",
            "score": 7
        }
    }
    
    EVENT_TEXT_STOP_TIME: int = 90
    EVENT_TEXT_SPEED: float = -18.0
    
    def __init__(self, game: Game):
        self.game = game
        
        self.current_score: int = 0
        
        self.current_rating_grade_index: int = 0
        
        self.event_text_queue: list[tuple[pygame.Surface, pygame.Rect]] = []
        self.current_event_displayed: tuple[pygame.Surface, pygame.Rect] | None = None
        self.event_text_stop_frame: int = 0
        
        self.fonts: dict[str, pygame.Font] = {
            "rating_name": pygame.font.SysFont("Arial", 18),
            "event": pygame.font.SysFont("Arial", 25, True)
        }
    
    def update_score_by_amount(self, amount: int) -> None:
        self.current_score = max(0, min(self.current_score + amount, self.max_rating_score))
        
        min_value = 0
        
        for i in range(len(self.ratings)):
            if i == len(self.ratings) - 1:
                self.current_rating_grade_index = i
                break
            
            rating = self.ratings[i]
            if min_value <= self.current_score <= rating["max_point"]:
                self.current_rating_grade_index = i
                break
            
            min_value = rating["max_point"] + 1
            
    
    def event_trigger(self, event_name: EventName) -> None | RatingEvent:
        rating_event = self.rating_event_points.get(event_name, None)

        if rating_event is None: return
        
        self.update_score_by_amount(rating_event["score"])
        
        text_surf = self.fonts["event"].render(
            rating_event["display"],
            True,
            color="red" if rating_event["score"] > 0 else "white"
        )
        
        text_rect = text_surf.get_rect(midleft=(self.game.window.get_width(), int(self.game.window.get_height() * 0.3)))
        
        self.event_text_queue.append((text_surf, text_rect))
        
        return rating_event
        
        
    def draw_bar(self) -> None:
        window = self.game.window
        
        current_rating = self.current_rating_grade
        
        max_value = self.current_rating_grade["max_point"] + 1
            
        if self.current_rating_grade_index == 0:
            min_value = 0
        else:
            min_value = self.ratings[self.current_rating_grade_index - 1]["max_point"] + 1
            
        bar_rect = pygame.Rect(
            int(window.get_width() - 100),
            window.get_height() - 200,
            20,
            100
        )
        
        bar_ratio = 1 if self.current_score == self.max_rating_score else (self.current_score - min_value) / (max_value - min_value)
        bar_length =  int(bar_rect.height * bar_ratio)
        
        filled_bar = pygame.Rect(
            *bar_rect.topleft,
            bar_rect.width,
            bar_length
        )
        
        pygame.draw.rect(
            window,
            "orange",
            filled_bar
        )
        
        pygame.draw.rect(
            window,
            "black",
            bar_rect,
            width=1
        )
        
        rating_name_surf = self.fonts["rating_name"].render(
            current_rating["display"],
            True,
            "white"
        )
        
        rating_name_rect = rating_name_surf.get_rect(
            midbottom=(bar_rect.centerx, bar_rect.top - 10)
        )
        
        window.blit(rating_name_surf, rating_name_rect)
        
    def draw_event_text(self) -> None:
        if self.current_event_displayed:
            surf, rect = self.current_event_displayed
            self.game.window.blit(surf, rect)
        
    def draw(self) -> None:
        self.draw_bar()
        self.draw_event_text()
        
    def manage_event_text(self) -> None:
        if self.current_event_displayed is None and self.event_text_queue:
            self.current_event_displayed = self.event_text_queue.pop(0)
            self.event_text_stop_frame = 0
            
        if self.current_event_displayed is not None:
            center_screen_x = int(self.game.window.get_width() // 2)
            surf, rect = self.current_event_displayed
            
            if rect.centerx - center_screen_x > 5 or self.event_text_stop_frame > self.EVENT_TEXT_STOP_TIME:
                rect.x += self.EVENT_TEXT_SPEED
            else:
                rect.centerx = center_screen_x
                self.event_text_stop_frame += 1
                
            dist_from_center = abs(rect.centerx - center_screen_x)
            
            surf.set_alpha(max(0, 255 * (1 - dist_from_center / 200)))
                
            if rect.right < 0:
                self.current_event_displayed = None
                
                
    def update(self) -> None:
        self.manage_event_text()
        
    @property
    def current_rating_grade(self) -> RatingGrade:
        return self.ratings[self.current_rating_grade_index]
        
        
        
        