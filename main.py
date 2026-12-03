import asyncio
import math
import random
import sys

import pygame


class Settings:
    WIDTH = 960
    HEIGHT = 640
    FPS = 60
    HUD_HEIGHT = 60
    DAY_LENGTH = 120.0
    MAX_FOOD = 9
    FOREST_X = 640
    POND_CENTER = (210, 470)
    POND_RADIUS = (170, 110)
    GRASS = (104, 176, 88)
    FOREST_GROUND = (66, 124, 66)
    WATER = (64, 144, 214)
    WATER_EDGE = (150, 200, 240)
    TRUNK = (110, 74, 44)
    CANOPY = (36, 104, 48)
    CANOPY_LIGHT = (52, 132, 60)
    DUCK_BODY = (250, 226, 60)
    DUCK_WING = (226, 196, 40)
    DUCK_BEAK = (244, 140, 30)
    WALK_SPEED = 120
    RUN_SPEED = 210
    SWIM_SPEED = 90
    FLY_SPEED = 180


class Needs:
    def __init__(self):
        self.hunger = 100.0
        self.thirst = 100.0
        self.energy = 100.0
        self.happiness = 100.0

    @staticmethod
    def clamp(value):
        return max(0.0, min(100.0, value))

    def update(self, dt, state, night):
        drain = {"idle": 0.6, "walk": 0.8, "run": 3.2, "swim": 1.5, "fly": 4.0}
        self.hunger -= 1.0 * dt
        self.thirst -= 1.3 * dt
        if state == "rest":
            self.energy += (14.0 if night else 9.0) * dt
        else:
            self.energy -= drain.get(state, 0.6) * dt
        if state == "swim":
            self.thirst += 25.0 * dt
        if min(self.hunger, self.thirst, self.energy) > 40:
            self.happiness += 1.5 * dt
        else:
            self.happiness -= 2.5 * dt
        self.hunger = self.clamp(self.hunger)
        self.thirst = self.clamp(self.thirst)
        self.energy = self.clamp(self.energy)
        self.happiness = self.clamp(self.happiness)

    def eat(self, amount):
        self.hunger = self.clamp(self.hunger + amount)

    def hurt(self, amount):
        self.happiness = self.clamp(self.happiness - amount)

    def exhausted(self):
        return self.happiness <= 0 or self.hunger <= 0 or self.thirst <= 0


class Food:
    def __init__(self, x, y):
        self.pos = pygame.Vector2(x, y)

    def draw(self, surface):
        x, y = int(self.pos.x), int(self.pos.y)
        pygame.draw.circle(surface, (200, 30, 50), (x, y), 6)
        pygame.draw.circle(surface, (255, 120, 130), (x - 2, y - 2), 2)
        pygame.draw.ellipse(surface, (40, 140, 50), (x + 1, y - 10, 7, 4))


class World:
    def __init__(self):
        self.trees = self.place_trees()
        self.foods = []
        self.spawn_timer = 0.0
        self.background = self.build_background()
        for _ in range(Settings.MAX_FOOD):
            self.spawn_food()

    def place_trees(self):
        trees = []
        attempts = 0
        while len(trees) < 14 and attempts < 500:
            attempts += 1
            x = random.randint(Settings.FOREST_X + 30, Settings.WIDTH - 30)
            y = random.randint(Settings.HUD_HEIGHT + 50, Settings.HEIGHT - 30)
            if all(math.hypot(x - tx, y - ty) > 80 for tx, ty in trees):
                trees.append((x, y))
        return trees

    def build_background(self):
        surface = pygame.Surface((Settings.WIDTH, Settings.HEIGHT))
        surface.fill(Settings.GRASS)
        pygame.draw.rect(
            surface,
            Settings.FOREST_GROUND,
            (Settings.FOREST_X, 0, Settings.WIDTH - Settings.FOREST_X, Settings.HEIGHT),
        )
        for _ in range(260):
            x = random.randint(0, Settings.WIDTH)
            y = random.randint(0, Settings.HEIGHT)
            base = Settings.FOREST_GROUND if x >= Settings.FOREST_X else Settings.GRASS
            shade = tuple(max(0, c - 18) for c in base)
            pygame.draw.line(surface, shade, (x, y), (x + 2, y - 5), 2)
        cx, cy = Settings.POND_CENTER
        rx, ry = Settings.POND_RADIUS
        pygame.draw.ellipse(
            surface, Settings.WATER_EDGE, (cx - rx - 8, cy - ry - 8, 2 * rx + 16, 2 * ry + 16)
        )
        pygame.draw.ellipse(surface, Settings.WATER, (cx - rx, cy - ry, 2 * rx, 2 * ry))
        for i in range(5):
            wx = cx - rx // 2 + i * rx // 2
            wy = cy - 30 + (i % 3) * 30
            pygame.draw.arc(surface, Settings.WATER_EDGE, (wx - 16, wy - 5, 32, 10), 0, math.pi, 2)
        for x, y in self.trees:
            pygame.draw.ellipse(surface, (40, 90, 44), (x - 22, y - 6, 44, 16))
            pygame.draw.rect(surface, Settings.TRUNK, (x - 6, y - 26, 12, 30))
        return surface

    def in_pond(self, pos):
        cx, cy = Settings.POND_CENTER
        rx, ry = Settings.POND_RADIUS
        return ((pos.x - cx) / rx) ** 2 + ((pos.y - cy) / ry) ** 2 <= 1

    def in_forest(self, pos):
        return pos.x >= Settings.FOREST_X

    def blocked(self, pos):
        return any(math.hypot(pos.x - tx, pos.y - ty) < 16 for tx, ty in self.trees)

    def spawn_food(self):
        for _ in range(60):
            pos = pygame.Vector2(
                random.randint(30, Settings.WIDTH - 30),
                random.randint(Settings.HUD_HEIGHT + 30, Settings.HEIGHT - 30),
            )
            if not self.in_pond(pos) and not self.blocked(pos):
                self.foods.append(Food(pos.x, pos.y))
                return

    def update(self, dt):
        if len(self.foods) < Settings.MAX_FOOD:
            self.spawn_timer += dt
            if self.spawn_timer >= 3.0:
                self.spawn_timer = 0.0
                self.spawn_food()

    def try_eat(self, pos):
        nearest = None
        best = 34.0
        for food in self.foods:
            distance = food.pos.distance_to(pos)
            if distance < best:
                best = distance
                nearest = food
        if nearest is None:
            return False
        self.foods.remove(nearest)
        return True

    def draw_ground(self, surface):
        surface.blit(self.background, (0, 0))
        for food in self.foods:
            food.draw(surface)

    def draw_canopies(self, surface):
        for x, y in self.trees:
            pygame.draw.circle(surface, Settings.CANOPY, (x, y - 40), 38)
            pygame.draw.circle(surface, Settings.CANOPY, (x - 22, y - 26), 26)
            pygame.draw.circle(surface, Settings.CANOPY, (x + 22, y - 26), 26)
            pygame.draw.circle(surface, Settings.CANOPY_LIGHT, (x - 8, y - 50), 18)


class Duck:
    def __init__(self):
        self.pos = pygame.Vector2(Settings.WIDTH // 2, Settings.HEIGHT // 2)
        self.facing = 1
        self.state = "idle"
        self.anim = 0.0
        self.font = pygame.font.SysFont(None, 28)

    def update(self, dt, keys, world, needs):
        direction = pygame.Vector2(
            (keys[pygame.K_RIGHT] or keys[pygame.K_d]) - (keys[pygame.K_LEFT] or keys[pygame.K_a]),
            (keys[pygame.K_DOWN] or keys[pygame.K_s]) - (keys[pygame.K_UP] or keys[pygame.K_w]),
        )
        moving = direction.length_squared() > 0
        flying = keys[pygame.K_SPACE] and needs.energy > 5
        resting = keys[pygame.K_r] and not moving and not flying
        swimming = world.in_pond(self.pos) and not flying
        running = (
            (keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])
            and moving
            and needs.energy > 5
            and not flying
            and not swimming
        )
        if resting:
            self.state = "rest"
        elif flying:
            self.state = "fly"
        elif swimming:
            self.state = "swim"
        elif running:
            self.state = "run"
        elif moving:
            self.state = "walk"
        else:
            self.state = "idle"
        speed = {
            "walk": Settings.WALK_SPEED,
            "run": Settings.RUN_SPEED,
            "swim": Settings.SWIM_SPEED,
            "fly": Settings.FLY_SPEED,
        }.get(self.state, 0)
        if moving and speed:
            direction = direction.normalize()
            if direction.x:
                self.facing = 1 if direction.x > 0 else -1
            step = direction * speed * dt
            for axis in (pygame.Vector2(step.x, 0), pygame.Vector2(0, step.y)):
                candidate = self.pos + axis
                if self.state == "fly" or not world.blocked(candidate):
                    self.pos = candidate
            self.pos.x = max(20, min(Settings.WIDTH - 20, self.pos.x))
            self.pos.y = max(Settings.HUD_HEIGHT + 20, min(Settings.HEIGHT - 20, self.pos.y))
        self.anim += dt * (2.0 if self.state in ("run", "fly") else 1.0)

    def push(self, direction, distance):
        self.pos += direction * distance
        self.pos.x = max(20, min(Settings.WIDTH - 20, self.pos.x))
        self.pos.y = max(Settings.HUD_HEIGHT + 20, min(Settings.HEIGHT - 20, self.pos.y))

    def draw(self, surface):
        x, y = self.pos.x, self.pos.y
        f = self.facing
        bob = 0.0
        if self.state in ("walk", "run"):
            bob = math.sin(self.anim * 12) * 2
        elif self.state == "swim":
            bob = math.sin(self.anim * 4) * 1.5
        if self.state == "fly":
            pygame.draw.ellipse(surface, (50, 80, 40), (x - 14, y + 8, 28, 8))
            y -= 24 + math.sin(self.anim * 8) * 3
        if self.state == "swim":
            for r in (22, 30):
                pygame.draw.ellipse(surface, Settings.WATER_EDGE, (x - r, y - r // 3 + 6, 2 * r, 2 * r // 3), 1)
            y += 6
        y += bob
        pygame.draw.ellipse(surface, Settings.DUCK_BODY, (x - 17, y - 10, 34, 24))
        wing_y = y - 4
        if self.state == "fly":
            flap = math.sin(self.anim * 16) * 12
            pygame.draw.ellipse(surface, Settings.DUCK_WING, (x - 12, wing_y - 14 - flap, 22, 12))
            pygame.draw.ellipse(surface, Settings.DUCK_WING, (x - 12, wing_y + 6 + flap, 22, 12))
        else:
            pygame.draw.ellipse(surface, Settings.DUCK_WING, (x - 12 - f * 2, wing_y, 20, 12))
        pygame.draw.circle(surface, Settings.DUCK_BODY, (int(x + f * 13), int(y - 14)), 10)
        beak = [
            (x + f * 21, y - 16),
            (x + f * 31, y - 13),
            (x + f * 21, y - 9),
        ]
        pygame.draw.polygon(surface, Settings.DUCK_BEAK, beak)
        if self.state == "rest":
            pygame.draw.line(
                surface, (30, 30, 30), (x + f * 12, y - 17), (x + f * 18, y - 17), 2
            )
            label = self.font.render("z z", True, (255, 255, 255))
            surface.blit(label, (x + f * 14 - 8, y - 42))
        else:
            pygame.draw.circle(surface, (255, 255, 255), (int(x + f * 15), int(y - 17)), 3)
            pygame.draw.circle(surface, (20, 20, 20), (int(x + f * 16), int(y - 17)), 2)
        if self.state in ("walk", "run") and int(self.anim * 6) % 2 == 0:
            pygame.draw.line(surface, Settings.DUCK_BEAK, (x - 4, y + 13), (x - 4, y + 19), 3)
        elif self.state in ("walk", "run"):
            pygame.draw.line(surface, Settings.DUCK_BEAK, (x + 6, y + 13), (x + 6, y + 19), 3)
        elif self.state == "idle":
            pygame.draw.line(surface, Settings.DUCK_BEAK, (x - 4, y + 13), (x - 4, y + 19), 3)
            pygame.draw.line(surface, Settings.DUCK_BEAK, (x + 6, y + 13), (x + 6, y + 19), 3)


class Fox:
    def __init__(self):
        self.pos = pygame.Vector2(820, 220)
        self.target = pygame.Vector2(self.pos)
        self.facing = -1
        self.cooldown = 0.0
        self.patrol_timer = 0.0

    def choose_target(self):
        self.target = pygame.Vector2(
            random.randint(Settings.FOREST_X - 40, Settings.WIDTH - 30),
            random.randint(Settings.HUD_HEIGHT + 30, Settings.HEIGHT - 30),
        )
        self.patrol_timer = random.uniform(2.0, 5.0)

    def update(self, dt, duck, world):
        self.cooldown = max(0.0, self.cooldown - dt)
        self.patrol_timer -= dt
        to_duck = duck.pos - self.pos
        chasing = (
            to_duck.length() < 170
            and duck.state not in ("fly", "swim")
            and self.cooldown <= 0
        )
        if chasing:
            direction = to_duck.normalize()
            speed = 105
        else:
            if self.patrol_timer <= 0 or self.pos.distance_to(self.target) < 8:
                self.choose_target()
            offset = self.target - self.pos
            direction = offset.normalize() if offset.length() > 0 else pygame.Vector2()
            speed = 55
        if direction.x:
            self.facing = 1 if direction.x > 0 else -1
        step = direction * speed * dt
        for axis in (pygame.Vector2(step.x, 0), pygame.Vector2(0, step.y)):
            candidate = self.pos + axis
            if not world.blocked(candidate) and not world.in_pond(candidate):
                self.pos = candidate
        self.pos.x = max(20, min(Settings.WIDTH - 20, self.pos.x))
        self.pos.y = max(Settings.HUD_HEIGHT + 20, min(Settings.HEIGHT - 20, self.pos.y))
        if (
            self.cooldown <= 0
            and self.pos.distance_to(duck.pos) < 28
            and duck.state not in ("fly",)
        ):
            self.cooldown = 3.0
            self.choose_target()
            return True
        return False

    def draw(self, surface):
        x, y = self.pos.x, self.pos.y
        f = self.facing
        pygame.draw.ellipse(surface, (220, 110, 40), (x - 20, y - 10, 40, 22))
        pygame.draw.polygon(
            surface,
            (220, 110, 40),
            [(x - f * 18, y), (x - f * 36, y - 10), (x - f * 30, y + 8)],
        )
        pygame.draw.polygon(
            surface,
            (255, 255, 255),
            [(x - f * 30, y - 6), (x - f * 36, y - 10), (x - f * 31, y + 4)],
        )
        pygame.draw.circle(surface, (220, 110, 40), (int(x + f * 18), int(y - 6)), 10)
        pygame.draw.polygon(
            surface,
            (180, 80, 30),
            [(x + f * 12, y - 12), (x + f * 14, y - 24), (x + f * 19, y - 14)],
        )
        pygame.draw.polygon(
            surface,
            (180, 80, 30),
            [(x + f * 19, y - 14), (x + f * 23, y - 23), (x + f * 25, y - 11)],
        )
        pygame.draw.circle(surface, (20, 20, 20), (int(x + f * 27), int(y - 5)), 3)
        pygame.draw.circle(surface, (20, 20, 20), (int(x + f * 21), int(y - 8)), 2)
        pygame.draw.line(surface, (90, 50, 20), (x - 8, y + 11), (x - 8, y + 18), 3)
        pygame.draw.line(surface, (90, 50, 20), (x + 8, y + 11), (x + 8, y + 18), 3)


class DayNight:
    def __init__(self):
        self.time = 0.0
        self.overlay = pygame.Surface((Settings.WIDTH, Settings.HEIGHT), pygame.SRCALPHA)

    def update(self, dt):
        self.time = (self.time + dt) % Settings.DAY_LENGTH

    @property
    def darkness(self):
        return (1 - math.cos(2 * math.pi * self.time / Settings.DAY_LENGTH)) / 2

    @property
    def is_night(self):
        return self.darkness > 0.6

    @property
    def label(self):
        if self.darkness < 0.35:
            return "Dia"
        if self.darkness < 0.65:
            return "Atardecer" if self.time < Settings.DAY_LENGTH / 2 else "Amanecer"
        return "Noche"

    def draw(self, surface):
        alpha = int(150 * self.darkness)
        if alpha > 0:
            self.overlay.fill((10, 16, 56, alpha))
            surface.blit(self.overlay, (0, 0))


class HUD:
    def __init__(self):
        self.font = pygame.font.SysFont(None, 24)
        self.small = pygame.font.SysFont(None, 20)
        self.bars = [
            ("Hambre", "hunger", (230, 130, 40)),
            ("Sed", "thirst", (60, 150, 230)),
            ("Energia", "energy", (240, 210, 50)),
            ("Felicidad", "happiness", (230, 90, 150)),
        ]

    def draw(self, surface, needs, daynight):
        pygame.draw.rect(surface, (24, 28, 40), (0, 0, Settings.WIDTH, Settings.HUD_HEIGHT))
        for index, (label, attr, color) in enumerate(self.bars):
            x = 16 + index * 190
            value = getattr(needs, attr)
            text = self.font.render(label, True, (240, 240, 240))
            surface.blit(text, (x, 6))
            pygame.draw.rect(surface, (60, 66, 84), (x, 30, 160, 16), border_radius=4)
            fill = color if value > 25 else (220, 50, 50)
            pygame.draw.rect(surface, fill, (x, 30, int(160 * value / 100), 16), border_radius=4)
        clock_text = self.font.render(daynight.label, True, (240, 240, 240))
        surface.blit(clock_text, (Settings.WIDTH - clock_text.get_width() - 16, 20))
        hint = self.small.render(
            "Mover: flechas/WASD   Correr: Shift   Volar: Espacio   Comer: E   Dormir: R   Salir: Esc",
            True,
            (230, 230, 230),
        )
        shadow = self.small.render(
            "Mover: flechas/WASD   Correr: Shift   Volar: Espacio   Comer: E   Dormir: R   Salir: Esc",
            True,
            (20, 20, 20),
        )
        surface.blit(shadow, (13, Settings.HEIGHT - 23))
        surface.blit(hint, (12, Settings.HEIGHT - 24))


class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Quack Life")
        self.screen = pygame.display.set_mode((Settings.WIDTH, Settings.HEIGHT))
        self.clock = pygame.time.Clock()
        self.title_font = pygame.font.SysFont(None, 96)
        self.font = pygame.font.SysFont(None, 34)
        self.small = pygame.font.SysFont(None, 26)
        self.hud = HUD()
        self.mode = "menu"
        self.menu_duck = Duck()
        self.reset()

    def reset(self):
        self.world = World()
        self.duck = Duck()
        self.fox = Fox()
        self.needs = Needs()
        self.daynight = DayNight()
        self.survived = 0.0
        self.flash = 0.0

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.quit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.quit()
                if event.key == pygame.K_RETURN:
                    if self.mode == "menu":
                        self.mode = "play"
                    elif self.mode == "over":
                        self.reset()
                        self.mode = "play"
                if event.key == pygame.K_e and self.mode == "play":
                    if self.world.try_eat(self.duck.pos):
                        self.needs.eat(25)

    def update(self, dt):
        if self.mode == "menu":
            self.menu_duck.anim += dt
            return
        if self.mode != "play":
            return
        keys = pygame.key.get_pressed()
        self.duck.update(dt, keys, self.world, self.needs)
        self.needs.update(dt, self.duck.state, self.daynight.is_night)
        self.world.update(dt)
        self.daynight.update(dt)
        if self.fox.update(dt, self.duck, self.world):
            self.needs.hurt(20)
            away = self.duck.pos - self.fox.pos
            if away.length() > 0:
                self.duck.push(away.normalize(), 50)
            self.flash = 0.35
        self.flash = max(0.0, self.flash - dt)
        self.survived += dt
        if self.needs.exhausted():
            self.mode = "over"

    def draw_play(self):
        self.world.draw_ground(self.screen)
        self.fox.draw(self.screen)
        if self.duck.state != "fly":
            self.duck.draw(self.screen)
        self.world.draw_canopies(self.screen)
        if self.duck.state == "fly":
            self.duck.draw(self.screen)
        self.daynight.draw(self.screen)
        if self.flash > 0:
            tint = pygame.Surface((Settings.WIDTH, Settings.HEIGHT), pygame.SRCALPHA)
            tint.fill((220, 30, 30, int(120 * self.flash / 0.35)))
            self.screen.blit(tint, (0, 0))
        self.hud.draw(self.screen, self.needs, self.daynight)

    def draw_centered(self, text, font, color, y):
        surface = font.render(text, True, color)
        self.screen.blit(surface, ((Settings.WIDTH - surface.get_width()) // 2, y))

    def draw_menu(self):
        self.screen.fill((120, 196, 240))
        pygame.draw.rect(self.screen, Settings.GRASS, (0, 440, Settings.WIDTH, 200))
        pygame.draw.ellipse(self.screen, Settings.WATER, (80, 480, 360, 120))
        self.menu_duck.pos = pygame.Vector2(Settings.WIDTH // 2, 400)
        self.menu_duck.state = "idle"
        self.menu_duck.draw(self.screen)
        self.draw_centered("Quack Life", self.title_font, (255, 255, 255), 90)
        self.draw_centered("Vive la vida de un pato", self.font, (30, 50, 80), 190)
        self.draw_centered("Presiona ENTER para jugar", self.font, (30, 50, 80), 250)
        self.draw_centered(
            "Come, bebe en el estanque, descansa y cuidate del zorro",
            self.small,
            (30, 50, 80),
            300,
        )

    def draw_over(self):
        self.draw_play()
        shade = pygame.Surface((Settings.WIDTH, Settings.HEIGHT), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 170))
        self.screen.blit(shade, (0, 0))
        self.draw_centered("Fin del juego", self.title_font, (255, 255, 255), 200)
        self.draw_centered(
            "Tiempo sobrevivido: " + str(int(self.survived)) + " s", self.font, (255, 255, 255), 300
        )
        self.draw_centered("Presiona ENTER para reiniciar", self.font, (255, 255, 255), 360)

    def draw(self):
        if self.mode == "menu":
            self.draw_menu()
        elif self.mode == "play":
            self.draw_play()
        else:
            self.draw_over()
        pygame.display.flip()

    def quit(self):
        pygame.quit()
        sys.exit()

    def run(self):
        while True:
            dt = min(self.clock.tick(Settings.FPS) / 1000.0, 0.05)
            self.handle_events()
            self.update(dt)
            self.draw()


if __name__ == "__main__":
    Game().run()