import pygame
import random
import json
import os
import sys
import math

# METRO DASH - single-file endless runner (simple flat UI)
# Install once: python -m pip install pygame
# Run: python metro_dash.py

pygame.init()

WIDTH, HEIGHT = 960, 640
FPS = 60
SCREEN = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("METRO DASH")
CLOCK = pygame.time.Clock()

# Fonts
FONT_TITLE = pygame.font.SysFont("arial", 64, bold=True)
FONT = pygame.font.SysFont("arial", 22, bold=True)
FONT_SMALL = pygame.font.SysFont("arial", 16, bold=True)
FONT_TINY = pygame.font.SysFont("arial", 13, bold=True)

# Simple flat palette
WHITE = (240, 240, 240)
MUTED = (140, 150, 165)
GOLD = (255, 203, 65)
BG = (96, 116, 146)
TRACK = (120, 139, 166)
LANE_LINE = (168, 185, 208)
RUNNER = (60, 150, 230)
SKIN = (235, 190, 150)
LEGS = (40, 50, 75)
TRAIN = (80, 200, 220)
CONE = (255, 130, 40)
CONE_STRIPE = (250, 250, 250)
SIGN = (230, 170, 60)
RED = (235, 80, 85)

SAVE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "metrodash_highscore.json")

HORIZON = 150
GROUND_Y = HEIGHT - 70
CENTER = WIDTH // 2


def load_best():
    try:
        with open(SAVE_PATH, "r", encoding="utf-8") as file:
            return max(0, int(json.load(file).get("best", 0)))
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return 0


def save_best(value):
    try:
        with open(SAVE_PATH, "w", encoding="utf-8") as file:
            json.dump({"best": int(value)}, file)
    except OSError:
        pass


best_score = load_best()


def text(surface, message, font, color, center):
    img = font.render(message, True, color)
    surface.blit(img, img.get_rect(center=center))


def write(message, font, color, pos, align="left"):
    img = font.render(message, True, color)
    rect = img.get_rect()
    if align == "right":
        rect.topright = pos
    else:
        rect.topleft = pos
    SCREEN.blit(img, rect)


def lane_center(lane, y):
    spread = 70 + (y - HORIZON) * 0.39
    return int(CENTER + (lane - 1) * spread)


def road_width(y):
    return int(190 + (y - HORIZON) * 1.10)


def draw_background(tick):
    SCREEN.fill(BG)

    # Track
    top_w = road_width(HORIZON)
    bottom_w = road_width(HEIGHT)
    pygame.draw.polygon(SCREEN, TRACK, [
        (CENTER - top_w // 2, HORIZON), (CENTER + top_w // 2, HORIZON),
        (CENTER + bottom_w // 2, HEIGHT), (CENTER - bottom_w // 2, HEIGHT)
    ])

    # Static lane dividers (no moving lines)
    for boundary in (-0.5, 0.5):
        x1 = int(CENTER + boundary * 70)
        x2 = int(CENTER + boundary * (70 + (HEIGHT - HORIZON) * 0.39))
        pygame.draw.line(SCREEN, LANE_LINE, (x1, HORIZON), (x2, HEIGHT), 2)


def draw_coin(x, y, radius):
    pygame.draw.circle(SCREEN, GOLD, (x, y), radius)


def draw_runner(x, base_y, jump_height, sliding, anim):
    y = base_y - int(jump_height)
    if sliding:
        pygame.draw.rect(SCREEN, RUNNER, (x - 30, y - 30, 60, 26), border_radius=8)
        return

    swing = int(math.sin(anim * 0.28) * 9)
    # Legs
    pygame.draw.line(SCREEN, LEGS, (x - 8, y - 28), (x - 14 + swing, y - 4), 8)
    pygame.draw.line(SCREEN, LEGS, (x + 8, y - 28), (x + 14 - swing, y - 4), 8)
    # Arms
    pygame.draw.line(SCREEN, SKIN, (x - 14, y - 61), (x - 27, y - 39 - swing), 6)
    pygame.draw.line(SCREEN, SKIN, (x + 14, y - 61), (x + 27, y - 39 + swing), 6)
    # Body
    pygame.draw.rect(SCREEN, RUNNER, (x - 18, y - 69, 36, 45), border_radius=8)
    # Head
    pygame.draw.circle(SCREEN, SKIN, (x, y - 86), 16)


def draw_obstacle(lane, y, kind):
    x = lane_center(lane, y)
    scale = max(0.38, min(1.15, (y - HORIZON + 100) / 450))
    w = int(68 * scale)
    if kind == "train":
        h = int(118 * scale)
        rect = pygame.Rect(x - w // 2, y - h, w, h)
        pygame.draw.rect(SCREEN, TRAIN, rect, border_radius=6)
    elif kind == "barrier":  # traffic cone: jump over
        h = int(68 * scale)
        base_half = w // 2
        pygame.draw.polygon(SCREEN, CONE, [
            (x - base_half, y), (x + base_half, y), (x, y - h)
        ])
        stripe_y = y - h // 2
        stripe_half = int(base_half * 0.5)
        pygame.draw.line(SCREEN, CONE_STRIPE, (x - stripe_half, stripe_y),
                         (x + stripe_half, stripe_y), max(2, int(6 * scale)))
        pygame.draw.rect(SCREEN, CONE_STRIPE, (x - base_half, y - 4, w, 4))
    else:  # overhead bar: slide under
        h = int(45 * scale)
        rect = pygame.Rect(x - w // 2, y - h, w, h)
        pygame.draw.rect(SCREEN, SIGN, rect, border_radius=4)


def new_game():
    return {
        "lane": 1, "x": float(lane_center(1, GROUND_Y)),
        "jump": 0.0, "jump_v": 0.0, "slide": 0.0,
        "coins": [], "obstacles": [],
        "score": 0.0, "coin_count": 0, "speed": 5.0,
        "obstacle_timer": 45.0, "coin_timer": 75.0,
        "anim": 0.0, "invulnerable": 0.0
    }


game = new_game()
state = "menu"
running = True
tick = 0


def reset_game():
    global game, state
    game = new_game()
    state = "playing"


def finish_game():
    global state, best_score
    state = "gameover"
    score = int(game["score"])
    if score > best_score:
        best_score = score
        save_best(best_score)


def spawn_obstacle():
    # Keep each spawn to one lane so the track is never fully blocked.
    lane = random.randrange(3)
    kind = random.choices(["barrier", "train", "sign"], weights=[4, 3, 3])[0]
    game["obstacles"].append({"lane": lane, "y": float(HORIZON - 25), "kind": kind})


def spawn_coin_line():
    lane = random.randrange(3)
    for index in range(6):
        game["coins"].append({"lane": lane, "y": float(HORIZON - 5 - index * 34)})


def draw_hud():
    write(f"SCORE {int(game['score']):06d}", FONT, WHITE, (20, 14))
    write(f"COINS {game['coin_count']:03d}", FONT_SMALL, GOLD, (20, 46))
    write(f"BEST {best_score:06d}", FONT_SMALL, MUTED, (WIDTH - 20, 18), "right")


def shade(alpha):
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((8, 10, 18, alpha))
    SCREEN.blit(overlay, (0, 0))


def draw_menu():
    shade(170)
    text(SCREEN, "METRO DASH", FONT_TITLE, GOLD, (CENTER, 220))
    text(SCREEN, "Press ENTER to play", FONT, WHITE, (CENTER, 310))
    text(SCREEN, f"Best: {best_score}", FONT_SMALL, MUTED, (CENTER, 355))
    text(SCREEN, "← → move    SPACE jump    ↓ slide    ESC pause",
         FONT_TINY, MUTED, (CENTER, 600))


def draw_overlay(title, subtitle, action, accent):
    shade(200)
    text(SCREEN, title, FONT_TITLE, accent, (CENTER, 250))
    text(SCREEN, subtitle, FONT, WHITE, (CENTER, 320))
    text(SCREEN, action, FONT_SMALL, MUTED, (CENTER, 380))


while running:
    dt = min(CLOCK.tick(FPS) / 16.6667, 2.0)
    tick += dt
    game["anim"] += dt

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                if state == "playing":
                    state = "paused"
                elif state == "paused":
                    state = "playing"
                elif state == "gameover":
                    state = "menu"  # ESC goes back to the menu, not out of the game
                else:
                    running = False  # ESC on the menu quits
            elif state == "menu":
                if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    reset_game()
            elif state == "playing":
                if event.key in (pygame.K_LEFT, pygame.K_a):
                    game["lane"] = max(0, game["lane"] - 1)
                elif event.key in (pygame.K_RIGHT, pygame.K_d):
                    game["lane"] = min(2, game["lane"] + 1)
                elif event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                    if game["jump"] <= 0 and game["slide"] <= 0:
                        game["jump_v"] = 15.5
                elif event.key in (pygame.K_DOWN, pygame.K_s):
                    if game["jump"] <= 0:
                        game["slide"] = 34
            elif state == "paused":
                if event.key in (pygame.K_RETURN, pygame.K_p):
                    state = "playing"
                elif event.key == pygame.K_m:
                    state = "menu"
            elif state == "gameover":
                if event.key in (pygame.K_RETURN, pygame.K_r):
                    reset_game()
                elif event.key == pygame.K_m:
                    state = "menu"

    if state == "playing":
        game["speed"] = min(13.0, game["speed"] + 0.0015 * dt)
        game["score"] += game["speed"] * 0.09 * dt
        game["invulnerable"] = max(0.0, game["invulnerable"] - dt)

        target_x = lane_center(game["lane"], GROUND_Y)
        game["x"] += (target_x - game["x"]) * min(1.0, 0.28 * dt)

        # Jump: positive value means height above the track.
        if game["jump_v"] > 0 or game["jump"] > 0:
            game["jump"] += game["jump_v"] * dt
            game["jump_v"] -= 0.78 * dt
            if game["jump"] <= 0:
                game["jump"] = 0
                game["jump_v"] = 0

        game["slide"] = max(0.0, game["slide"] - dt)

        game["obstacle_timer"] -= dt
        if game["obstacle_timer"] <= 0:
            spawn_obstacle()
            game["obstacle_timer"] = random.uniform(52, 76) * (5 / game["speed"]) ** 0.35

        game["coin_timer"] -= dt
        if game["coin_timer"] <= 0:
            spawn_coin_line()
            game["coin_timer"] = random.uniform(90, 125)

        # Move and collect coins
        for coin in game["coins"]:
            coin["y"] += game["speed"] * dt
            if coin["lane"] == game["lane"] and abs(coin["y"] - (GROUND_Y - 35)) < 28:
                coin["y"] = HEIGHT + 200
                game["coin_count"] += 1
                game["score"] += 25
        game["coins"] = [c for c in game["coins"] if c["y"] < HEIGHT + 30]

        # Obstacle collision uses a small time window at the player's feet.
        for obstacle in game["obstacles"]:
            obstacle["y"] += game["speed"] * dt
            if obstacle["lane"] != game["lane"]:
                continue
            if GROUND_Y - 45 <= obstacle["y"] <= GROUND_Y + 8:
                kind = obstacle["kind"]
                if kind == "barrier":
                    safe = game["jump"] > 35
                elif kind == "sign":
                    safe = game["slide"] > 0
                else:
                    safe = False
                if not safe and game["invulnerable"] <= 0:
                    finish_game()
                    break
        game["obstacles"] = [o for o in game["obstacles"] if o["y"] < HEIGHT + 140]

    # Draw scene
    draw_background(tick)

    # Coins and obstacles are drawn behind the player.
    if state in ("playing", "paused", "gameover"):
        for coin in game["coins"]:
            y = int(coin["y"])
            if HORIZON - 10 < y < HEIGHT + 20:
                x = lane_center(coin["lane"], y)
                radius = max(5, min(16, int(5 + (y - HORIZON) * 0.025)))
                draw_coin(x, y, radius)

        for obstacle in sorted(game["obstacles"], key=lambda item: item["y"]):
            y = int(obstacle["y"])
            if HORIZON - 80 < y < HEIGHT + 150:
                draw_obstacle(obstacle["lane"], y, obstacle["kind"])

    if state == "playing":
        draw_runner(int(game["x"]), GROUND_Y, game["jump"], game["slide"] > 0, game["anim"])
        draw_hud()
        text(SCREEN, f"SPEED {game['speed']:.1f}", FONT_TINY, MUTED, (CENTER, 22))
    elif state == "menu":
        draw_runner(CENTER, GROUND_Y, 0, False, tick)
        draw_menu()
    elif state == "paused":
        draw_runner(int(game["x"]), GROUND_Y, game["jump"], False, game["anim"])
        draw_hud()
        draw_overlay("PAUSED", "Take a breath.", "ENTER / P  resume     M  menu", GOLD)
    elif state == "gameover":
        draw_runner(CENTER, GROUND_Y, 0, False, tick)
        draw_hud()
        draw_overlay("RUN OVER", f"Score {int(game['score'])}     Coins {game['coin_count']}",
                     "ENTER / R  play again     ESC / M  menu", RED)

    pygame.display.flip()

pygame.quit()
sys.exit()