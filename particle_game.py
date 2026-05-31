"""
粒子特效小游戏 - Particle Effects Game
鼠标点击/拖动产生粒子，收集星星得分，躲避炸弹
"""

import pygame
import random
import math
import sys

# 初始化
pygame.init()

# 屏幕设置
WIDTH, HEIGHT = 900, 650
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("✨ 粒子特效小游戏 - Particle Effects Game")
clock = pygame.time.Clock()

# 颜色定义
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GOLD = (255, 215, 0)
RED = (255, 50, 50)
CYAN = (0, 255, 255)
MAGENTA = (255, 0, 255)
GREEN = (50, 255, 50)
DARK_BG = (15, 15, 30)

# 字体
font_large = pygame.font.SysFont("microsoftyahei", 48, bold=True)
font_med = pygame.font.SysFont("microsoftyahei", 28)
font_small = pygame.font.SysFont("microsoftyahei", 20)


# ========== 粒子系统 ==========

class Particle:
    """基础粒子"""

    def __init__(self, x, y, color=None, vel_x=None, vel_y=None, size=None, life=None):
        self.x = x
        self.y = y
        self.color = color or self._random_bright_color()
        self.vel_x = vel_x or random.uniform(-4, 4)
        self.vel_y = vel_y or random.uniform(-4, 4)
        self.size = size or random.uniform(2, 6)
        self.max_life = life or random.randint(30, 80)
        self.life = self.max_life
        self.gravity = 0.05

    @staticmethod
    def _random_bright_color():
        return (
            random.randint(100, 255),
            random.randint(100, 255),
            random.randint(100, 255),
        )

    def update(self):
        self.x += self.vel_x
        self.y += self.vel_y
        self.vel_y += self.gravity
        self.vel_x *= 0.99
        self.life -= 1
        self.size *= 0.97

    def draw(self, surface):
        alpha = max(0, self.life / self.max_life)
        r = int(self.color[0] * alpha)
        g = int(self.color[1] * alpha)
        b = int(self.color[2] * alpha)
        if self.size > 0.5:
            pygame.draw.circle(surface, (r, g, b), (int(self.x), int(self.y)), max(1, int(self.size)))

    @property
    def alive(self):
        return self.life > 0 and self.size > 0.3


class FireParticle(Particle):
    """火焰粒子"""

    def __init__(self, x, y):
        super().__init__(x, y, color=None, vel_x=random.uniform(-1.5, 1.5),
                         vel_y=random.uniform(-5, -1), size=random.uniform(3, 8),
                         life=random.randint(20, 50))
        self.gravity = -0.02
        self.colors = [
            (255, 100, 0), (255, 150, 0), (255, 200, 50),
            (255, 80, 0), (200, 50, 0), (255, 255, 100),
        ]
        self.color = random.choice(self.colors)

    def update(self):
        super().update()
        self.vel_x += random.uniform(-0.3, 0.3)
        self.size *= 0.95


class StarParticle(Particle):
    """星星旋转粒子"""

    def __init__(self, x, y):
        angle = random.uniform(0, 2 * math.pi)
        speed = random.uniform(1, 3)
        super().__init__(x, y, color=(255, 215, 0),
                         vel_x=math.cos(angle) * speed,
                         vel_y=math.sin(angle) * speed,
                         size=random.uniform(1, 4), life=random.randint(40, 70))
        self.angle = angle
        self.rot_speed = random.uniform(0.05, 0.15)

    def update(self):
        self.angle += self.rot_speed
        self.vel_x += math.cos(self.angle) * 0.1
        self.vel_y += math.sin(self.angle) * 0.1
        super().update()


class TrailParticle(Particle):
    """拖尾粒子"""

    def __init__(self, x, y, color):
        super().__init__(x, y, color=color,
                         vel_x=random.uniform(-0.5, 0.5),
                         vel_y=random.uniform(-0.5, 0.5),
                         size=random.uniform(2, 5), life=random.randint(15, 30))
        self.gravity = 0


class SpiralParticle(Particle):
    """螺旋粒子"""

    def __init__(self, x, y, color=None):
        super().__init__(x, y, color=color or CYAN,
                         vel_x=0, vel_y=0,
                         size=random.uniform(2, 4), life=random.randint(50, 90))
        self.angle = random.uniform(0, 2 * math.pi)
        self.radius = 0
        self.center_x = x
        self.center_y = y
        self.expansion = random.uniform(1.5, 3)
        self.rot_speed = random.uniform(0.08, 0.15)
        self.gravity = 0

    def update(self):
        self.angle += self.rot_speed
        self.radius += self.expansion
        self.x = self.center_x + math.cos(self.angle) * self.radius
        self.y = self.center_y + math.sin(self.angle) * self.radius
        self.life -= 1
        self.size *= 0.98


# ========== 游戏对象 ==========

class Star:
    """可收集的星星"""

    def __init__(self):
        self.x = random.randint(50, WIDTH - 50)
        self.y = random.randint(50, HEIGHT - 100)
        self.size = random.randint(12, 20)
        self.angle = 0
        self.pulse = 0
        self.points = 0  # animation

    def update(self):
        self.angle += 0.03
        self.pulse += 0.1

    def draw(self, surface):
        s = self.size + math.sin(self.pulse) * 3
        # 绘制发光效果
        glow_size = int(s * 1.8)
        glow_surf = pygame.Surface((glow_size * 2, glow_size * 2), pygame.SRCALPHA)
        alpha = 80 + int(math.sin(self.pulse) * 30)
        pygame.draw.circle(glow_surf, (255, 215, 0, alpha), (glow_size, glow_size), glow_size)
        surface.blit(glow_surf, (int(self.x) - glow_size, int(self.y) - glow_size))

        # 绘制星星形状
        points = []
        for i in range(10):
            a = self.angle + (i * math.pi / 5)
            r = s if i % 2 == 0 else s * 0.45
            px = self.x + math.cos(a) * r
            py = self.y + math.sin(a) * r
            points.append((px, py))
        pygame.draw.polygon(surface, GOLD, points)
        pygame.draw.polygon(surface, (255, 240, 150), points, 2)

    def collides_with(self, x, y, radius=25):
        dist = math.hypot(self.x - x, self.y - y)
        return dist < radius + self.size


class Bomb:
    """炸弹障碍物"""

    def __init__(self):
        self.x = random.randint(50, WIDTH - 50)
        self.y = random.randint(50, HEIGHT - 100)
        self.size = random.randint(15, 22)
        self.angle = 0
        self.pulse = random.uniform(0, math.pi * 2)
        self.speed_x = random.choice([-1, 1]) * random.uniform(0.5, 1.5)
        self.speed_y = random.choice([-1, 1]) * random.uniform(0.5, 1.5)

    def update(self):
        self.angle += 0.05
        self.pulse += 0.08
        self.x += self.speed_x
        self.y += self.speed_y
        if self.x < 30 or self.x > WIDTH - 30:
            self.speed_x *= -1
        if self.y < 30 or self.y > HEIGHT - 80:
            self.speed_y *= -1
        self.x = max(30, min(WIDTH - 30, self.x))
        self.y = max(30, min(HEIGHT - 80, self.y))

    def draw(self, surface):
        s = self.size + math.sin(self.pulse) * 2
        # 红色发光
        glow_size = int(s * 2)
        glow_surf = pygame.Surface((glow_size * 2, glow_size * 2), pygame.SRCALPHA)
        alpha = 60 + int(math.sin(self.pulse) * 30)
        pygame.draw.circle(glow_surf, (255, 0, 0, alpha), (glow_size, glow_size), glow_size)
        surface.blit(glow_surf, (int(self.x) - glow_size, int(self.y) - glow_size))

        # 炸弹主体
        pygame.draw.circle(surface, (80, 80, 80), (int(self.x), int(self.y)), int(s))
        pygame.draw.circle(surface, (50, 50, 50), (int(self.x), int(self.y)), int(s), 2)
        # 引线
        end_x = self.x + math.cos(self.angle - 0.8) * s * 1.2
        end_y = self.y + math.sin(self.angle - 0.8) * s * 1.2
        pygame.draw.line(surface, (150, 100, 50), (int(self.x), int(self.y - s)),
                         (int(end_x), int(end_y)), 2)
        # 火花
        spark_alpha = random.randint(150, 255)
        spark_surf = pygame.Surface((10, 10), pygame.SRCALPHA)
        pygame.draw.circle(spark_surf, (255, 200, 50, spark_alpha), (5, 5), random.randint(2, 4))
        surface.blit(spark_surf, (int(end_x) - 5, int(end_y) - 5))

    def collides_with(self, x, y, radius=20):
        dist = math.hypot(self.x - x, self.y - y)
        return dist < radius + self.size


class CursorEffect:
    """鼠标光标特效"""

    def __init__(self):
        self.trail = []
        self.max_trail = 20

    def update(self, mx, my):
        self.trail.append((mx, my))
        if len(self.trail) > self.max_trail:
            self.trail.pop(0)

    def draw(self, surface):
        for i, (x, y) in enumerate(self.trail):
            alpha = int(255 * (i / len(self.trail))) if self.trail else 0
            size = int(3 + (i / len(self.trail)) * 5) if self.trail else 3
            r = int(CYAN[0] * alpha / 255)
            g = int(CYAN[1] * alpha / 255)
            b = int(CYAN[2] * alpha / 255)
            s = pygame.Surface((size * 2, size * 2), pygame.SRCALPHA)
            pygame.draw.circle(s, (r, g, b, alpha), (size, size), size)
            surface.blit(s, (int(x) - size, int(y) - size))


# ========== 特效生成器 ==========

def spawn_click_particles(x, y, particles, count=30):
    """点击时爆发粒子"""
    for _ in range(count):
        angle = random.uniform(0, 2 * math.pi)
        speed = random.uniform(2, 8)
        p = Particle(x, y,
                     vel_x=math.cos(angle) * speed,
                     vel_y=math.sin(angle) * speed,
                     size=random.uniform(2, 7),
                     life=random.randint(25, 60))
        particles.append(p)


def spawn_fire_trail(x, y, particles, count=5):
    """火焰拖尾"""
    for _ in range(count):
        particles.append(FireParticle(x + random.uniform(-10, 10), y))


def spawn_spiral(x, y, particles, count=20):
    """螺旋特效"""
    for _ in range(count):
        particles.append(SpiralParticle(x, y))


def spawn_explosion(x, y, particles, count=50):
    """爆炸特效"""
    colors = [(255, 100, 0), (255, 200, 0), (255, 50, 0), (255, 255, 100)]
    for _ in range(count):
        angle = random.uniform(0, 2 * math.pi)
        speed = random.uniform(3, 12)
        color = random.choice(colors)
        p = Particle(x, y, color=color,
                     vel_x=math.cos(angle) * speed,
                     vel_y=math.sin(angle) * speed,
                     size=random.uniform(3, 10),
                     life=random.randint(30, 70))
        particles.append(p)


def spawn_star_collect(x, y, particles):
    """收集星星特效"""
    for _ in range(15):
        particles.append(StarParticle(x, y))
    for _ in range(25):
        angle = random.uniform(0, 2 * math.pi)
        speed = random.uniform(2, 6)
        p = Particle(x, y, color=GOLD,
                     vel_x=math.cos(angle) * speed,
                     vel_y=math.sin(angle) * speed,
                     size=random.uniform(3, 8),
                     life=random.randint(20, 50))
        particles.append(p)


def spawn_bomb_hit(x, y, particles):
    """炸弹爆炸特效"""
    # 大爆炸
    spawn_explosion(x, y, particles, 80)
    # 烟雾
    for _ in range(30):
        p = Particle(x, y,
                     color=(random.randint(40, 80), random.randint(40, 80), random.randint(40, 80)),
                     vel_x=random.uniform(-3, 3),
                     vel_y=random.uniform(-5, -1),
                     size=random.uniform(8, 20),
                     life=random.randint(40, 80))
        p.gravity = -0.03
        particles.append(p)


# ========== 粒子文字特效 ==========

class TextParticle:
    """浮动文字粒子"""

    def __init__(self, x, y, text, color=GOLD):
        self.x = x
        self.y = y
        self.text = text
        self.color = color
        self.life = 60
        self.max_life = 60
        self.vel_y = -2

    def update(self):
        self.y += self.vel_y
        self.vel_y *= 0.97
        self.life -= 1

    def draw(self, surface):
        alpha = max(0, self.life / self.max_life)
        r = int(self.color[0] * alpha)
        g = int(self.color[1] * alpha)
        b = int(self.color[2] * alpha)
        text_surf = font_med.render(self.text, True, (r, g, b))
        surface.blit(text_surf, (int(self.x) - text_surf.get_width() // 2, int(self.y)))

    @property
    def alive(self):
        return self.life > 0


# ========== 绘制背景 ==========

def draw_starfield(surface, stars_bg):
    """绘制星空背景"""
    for i, (x, y, brightness, twinkle) in enumerate(stars_bg):
        twinkle += 0.05
        b = int(brightness * (0.6 + 0.4 * math.sin(twinkle)))
        b = max(30, min(255, b))
        pygame.draw.circle(surface, (b, b, b + 20), (int(x), int(y)), 1)
        stars_bg[i] = (x, y, brightness, twinkle)


def draw_grid(surface):
    """绘制背景网格"""
    grid_color = (30, 30, 60)
    for x in range(0, WIDTH, 50):
        pygame.draw.line(surface, grid_color, (x, 0), (x, HEIGHT))
    for y in range(0, HEIGHT, 50):
        pygame.draw.line(surface, grid_color, (0, y), (WIDTH, y))


def draw_hud(surface, score, lives, combo, level):
    """绘制HUD"""
    # 半透明背景条
    hud_surf = pygame.Surface((WIDTH, 50), pygame.SRCALPHA)
    hud_surf.fill((0, 0, 0, 120))
    surface.blit(hud_surf, (0, 0))

    # 分数
    score_text = font_med.render(f"得分: {score}", True, GOLD)
    surface.blit(score_text, (20, 10))

    # 连击
    if combo > 1:
        combo_text = font_med.render(f"连击 x{combo}!", True, CYAN)
        surface.blit(combo_text, (200, 10))

    # 关卡
    level_text = font_med.render(f"关卡 {level}", True, GREEN)
    surface.blit(level_text, (WIDTH // 2 - level_text.get_width() // 2, 10))

    # 生命
    for i in range(lives):
        x = WIDTH - 40 - i * 35
        pygame.draw.polygon(surface, RED, [
            (x, 20), (x + 7, 12), (x + 14, 20), (x + 7, 30)
        ])
        pygame.draw.polygon(surface, RED, [
            (x + 14, 20), (x + 21, 12), (x + 28, 20), (x + 21, 30)
        ])


def draw_instructions(surface):
    """绘制操作说明"""
    lines = [
        "鼠标点击/拖动 -> 产生粒子特效",
        "收集 ⭐ 得分    躲避 💣 炸弹",
        "空格键 -> 螺旋特效    右键 -> 火焰拖尾",
        "按 R 重新开始",
    ]
    for i, line in enumerate(lines):
        text = font_small.render(line, True, (180, 180, 200))
        surface.blit(text, (WIDTH // 2 - text.get_width() // 2, HEIGHT - 95 + i * 22))


# ========== 游戏主循环 ==========

def main():
    # 游戏状态
    particles = []
    text_particles = []
    stars = []
    bombs = []
    cursor_effect = CursorEffect()

    score = 0
    lives = 5
    combo = 0
    combo_timer = 0
    level = 1
    game_over = False
    frame_count = 0
    shake_timer = 0
    shake_intensity = 0

    # 生成星空背景
    stars_bg = []
    for _ in range(150):
        stars_bg.append((
            random.randint(0, WIDTH),
            random.randint(0, HEIGHT),
            random.randint(80, 200),
            random.uniform(0, math.pi * 2)
        ))

    # 初始星星和炸弹
    for _ in range(3):
        stars.append(Star())
    bombs.append(Bomb())

    spawn_timer = 0

    running = True
    while running:
        frame_count += 1
        mx, my = pygame.mouse.get_pos()

        # ========== 事件处理 ==========
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                if event.key == pygame.K_r:
                    # 重置游戏
                    particles.clear()
                    text_particles.clear()
                    stars.clear()
                    bombs.clear()
                    score = 0
                    lives = 5
                    combo = 0
                    level = 1
                    game_over = False
                    for _ in range(3):
                        stars.append(Star())
                    bombs.append(Bomb())

                if event.key == pygame.K_SPACE and not game_over:
                    spawn_spiral(mx, my, particles)

            if event.type == pygame.MOUSEBUTTONDOWN and not game_over:
                if event.button == 1:  # 左键
                    spawn_click_particles(mx, my, particles, 35)
                if event.button == 3:  # 右键
                    spawn_fire_trail(mx, my, particles, 10)

        if game_over:
            # 游戏结束画面
            screen.fill(DARK_BG)
            draw_starfield(screen, stars_bg)

            # 爆炸粒子继续更新
            for p in particles[:]:
                p.update()
                if not p.alive:
                    particles.remove(p)
                else:
                    p.draw(screen)

            # Game Over 文字
            go_text = font_large.render("游戏结束!", True, RED)
            screen.blit(go_text, (WIDTH // 2 - go_text.get_width() // 2, HEIGHT // 2 - 60))
            score_text = font_med.render(f"最终得分: {score}", True, GOLD)
            screen.blit(score_text, (WIDTH // 2 - score_text.get_width() // 2, HEIGHT // 2 + 10))
            restart_text = font_small.render("按 R 重新开始", True, WHITE)
            screen.blit(restart_text, (WIDTH // 2 - restart_text.get_width() // 2, HEIGHT // 2 + 60))

            pygame.display.flip()
            clock.tick(60)
            continue

        # ========== 更新 ==========

        # 鼠标拖动产生火焰拖尾
        if pygame.mouse.get_pressed()[0]:
            spawn_fire_trail(mx, my, particles, 3)

        cursor_effect.update(mx, my)

        # 更新粒子
        for p in particles[:]:
            p.update()
            if not p.alive:
                particles.remove(p)

        for tp in text_particles[:]:
            tp.update()
            if not tp.alive:
                text_particles.remove(tp)

        # 更新星星
        for s in stars:
            s.update()

        # 更新炸弹
        for b in bombs:
            b.update()

        # 碰撞检测 - 收集星星
        for s in stars[:]:
            if s.collides_with(mx, my, 30):
                combo += 1
                combo_timer = 120
                points = 10 * combo
                score += points
                spawn_star_collect(s.x, s.y, particles)
                text_particles.append(TextParticle(s.x, s.y - 20, f"+{points}", GOLD))
                stars.remove(s)
                stars.append(Star())

                # 升级检测
                if score >= level * 100:
                    level += 1
                    text_particles.append(TextParticle(WIDTH // 2, HEIGHT // 2, f"关卡 {level}!", GREEN))
                    spawn_explosion(WIDTH // 2, HEIGHT // 2, particles, 100)

        # 碰撞检测 - 炸弹
        for b in bombs[:]:
            if b.collides_with(mx, my, 25):
                lives -= 1
                combo = 0
                spawn_bomb_hit(b.x, b.y, particles)
                text_particles.append(TextParticle(b.x, b.y - 20, "-1 生命!", RED))
                shake_timer = 15
                shake_intensity = 8
                bombs.remove(b)
                bombs.append(Bomb())

                if lives <= 0:
                    game_over = True
                    spawn_explosion(WIDTH // 2, HEIGHT // 2, particles, 150)

        # 连击计时
        if combo_timer > 0:
            combo_timer -= 1
        else:
            combo = 0

        # 震屏效果
        if shake_timer > 0:
            shake_timer -= 1

        # 生成管理
        spawn_timer += 1
        if spawn_timer > 180:  # 每3秒
            spawn_timer = 0
            if len(stars) < 3 + level:
                stars.append(Star())
            if len(bombs) < min(1 + level // 2, 6):
                bombs.append(Bomb())

        # ========== 绘制 ==========
        # 震屏偏移
        ox, oy = 0, 0
        if shake_timer > 0:
            ox = random.randint(-shake_intensity, shake_intensity)
            oy = random.randint(-shake_intensity, shake_intensity)

        screen.fill(DARK_BG)
        draw_grid(screen)
        draw_starfield(screen, stars_bg)

        # 绘制游戏对象（带偏移）
        for s in stars:
            s.draw(screen)
        for b in bombs:
            b.draw(screen)

        # 绘制粒子
        for p in particles:
            p.draw(screen)

        # 绘制浮动文字
        for tp in text_particles:
            tp.draw(screen)

        # 绘制鼠标效果
        cursor_effect.draw(screen)

        # 绘制光标
        pygame.draw.circle(screen, WHITE, (mx, my), 4, 1)

        # HUD
        draw_hud(screen, score, lives, combo, level)
        draw_instructions(screen)

        # 帧率
        fps_text = font_small.render(f"FPS: {int(clock.get_fps())}  粒子数: {len(particles)}", True, (100, 100, 120))
        screen.blit(fps_text, (WIDTH - 220, HEIGHT - 25))

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
