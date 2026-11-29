import time

import pygame


class JukeBox:
    
    BASE_VOLUME: float = 0.4
    
    def __init__(self):
        pygame.mixer.init()
        
        self.next_track: tuple[str, float] | None = None
        self.next_track_time: float | None = None
        
        self.current_track_playing: str = None
        
        self.fadeout_time: float | None = None 
          
    def play(self, track_path: str, fade_in: float = 1.0, fadeout: float = 1.5) -> None:
        
        self.next_track = (track_path, fade_in)
        
        # self.next_track_time = time.time() + fadeout
        # self.fadeout_time = fadeout
        self.stop()
        
    def stop(self, fadeout: float = 1.5) -> None:
        self.fadeout_time = fadeout 
        self.next_track_time = time.time() + fadeout
        
    def update(self) -> None:
        if self.next_track is not None and self.next_track_time is None:
            track_path, fade_in = self.next_track
            pygame.mixer.music.load(track_path)
            pygame.mixer.music.play(1, fade_ms=int(fade_in * 1000))
            pygame.mixer.music.set_volume(self.BASE_VOLUME)
            self.next_track = None
            self.next_track_time = None
            self.current_track_playing = track_path
            
            pygame.mixer.music.set_endevent()
            
        # elif self.next_track is not None and self.next_track_time is not None:
        elif self.fadeout_time:
            time_remaining = self.next_track_time - time.time()
            pygame.mixer.music.set_volume(self.BASE_VOLUME * (time_remaining / self.fadeout_time))
            
            if time_remaining < 0:
                self.next_track_time = None
                self.fadeout_time = None
                self.current_track_playing = None
                
        if not pygame.mixer.music.get_busy():
            self.next_track_time = None
            self.fadeout_time = None
            self.current_track_playing = None 
            