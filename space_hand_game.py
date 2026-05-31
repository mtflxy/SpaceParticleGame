"""
太空粒子特效双手控制游戏 - Space Particle Hand Game (Dual Hand Edition)
左手 = 移动飞船，右手 = 瞄准/射击/技能
MediaPipe 双手检测 + 21 关键点
"""

import pygame
import cv2
import numpy as np
import random
import math
import sys
import threading
import time
import mediapipe as mp
from mediapipe.python.solutions import hands as mp_hands_module

# ========== 初始化 ==========
pygame.init()

WIDTH, HEIGHT = 1280, 800
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("星河双手 - 太空粒子战斗")
clock = pygame.time.Clock()

# 字体
FONT_NAME = "microsoftyahei"
font_huge  = pygame.font.SysFont(FONT_NAME, 72, bold=True)
font_large = pygame.font.SysFont(FONT_NAME, 44, bold=True)
font_med   = pygame.font.SysFont(FONT_NAME, 26, bold=True)
font_small = pygame.font.SysFont(FONT_NAME, 18)
font_tiny  = pygame.font.SysFont(FONT_NAME, 14)

# 配色
WHITE   = (255, 255, 255)
GOLD    = (255, 215, 80)
CYAN    = (80, 230, 255)
MAGENTA = (255, 100, 220)
RED     = (255, 80, 100)
GREEN   = (120, 255, 160)
PURPLE  = (180, 100, 255)
ORANGE  = (255, 160, 80)
DEEP    = (5, 5, 20)


# ========== 工具函数 ==========

def _clamp_color(c):
    """裁剪颜色到 0-255，保证传给 pygame.font.render 不报错"""
    if len(c) == 4:
        return (max(0,min(255,int(c[0]))), max(0,min(255,int(c[1]))),
                max(0,min(255,int(c[2]))), max(0,min(255,int(c[3]))))
    return (max(0,min(255,int(c[0]))), max(0,min(255,int(c[1]))), max(0,min(255,int(c[2]))))

def render_text(text, font, color, glow=None):
    """带辉光描边的文本"""
    color = _clamp_color(color)
    if glow is None: glow = color
    else: glow = _clamp_color(glow)
    base = font.render(text, True, color)
    w, h = base.get_size()
    surf = pygame.Surface((w+8, h+8), pygame.SRCALPHA)
    g = font.render(text, True, glow)
    for dx, dy in [(-2,0),(2,0),(0,-2),(0,2)]:
        s = g.copy()
        s.set_alpha(80)
        surf.blit(s, (dx+4, dy+4))
    surf.blit(base, (4, 4))
    return surf

def draw_gradient_rect(surface, rect, c1, c2, vertical=True):
    x, y, w, h = rect
    steps = h if vertical else w
    for i in range(steps):
        t = i / max(1, steps-1)
        c = (int(c1[0]*(1-t)+c2[0]*t), int(c1[1]*(1-t)+c2[1]*t), int(c1[2]*(1-t)+c2[2]*t))
        if vertical: pygame.draw.line(surface, c, (x, y+i), (x+w, y+i))
        else: pygame.draw.line(surface, c, (x+i, y), (x+i, y+h))


# ========== 双手追踪 ==========

class HandTracker:
    """MediaPipe 双手追踪：左右手分别识别"""

    def __init__(self):
        self.cap = None
        self.running = False
        self.thread = None
        # 左右手状态
        self.left  = {"pos": None, "fist": False, "open": False, "point": False, "pinch": False, "detected": False, "fingers": 0, "orient": 0.0}
        self.right = {"pos": None, "fist": False, "open": False, "point": False, "pinch": False, "detected": False, "fingers": 0, "orient": 0.0}
        self.frame_small = None
        self.lock = threading.Lock()

        # 平滑
        self._sx_l, self._sy_l = 0.3, 0.5
        self._sx_r, self._sy_r = 0.7, 0.5
        self._alpha = 0.4
        # 朝向平滑（用 cos/sin 分量平滑，避免角度跳变）
        self._or_l_cos, self._or_l_sin = 1.0, 0.0
        self._or_r_cos, self._or_r_sin = 1.0, 0.0
        self._or_alpha = 0.5

        self._buf_l_x, self._buf_l_y = [], []
        self._buf_r_x, self._buf_r_y = [], []
        self._buf_size = 5

        self._lost_l = 0; self._lost_r = 0

        self._mp_hands = mp_hands_module
        self._hands = None

    def start(self):
        self.cap = cv2.VideoCapture(0)
        if not self.cap.isOpened():
            print("ERROR: No camera!"); return
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self._hands = self._mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=2,
            model_complexity=1,
            min_detection_confidence=0.6,
            min_tracking_confidence=0.55,
        )
        self.running = True
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        if self.thread: self.thread.join(timeout=2)
        if self._hands: self._hands.close()
        if self.cap: self.cap.release()

    def _analyze_hand(self, lm):
        """分析单只手，返回 pos / 手势 / 朝向角度"""
        palm_x = (lm[0].x + lm[9].x) / 2
        palm_y = (lm[0].y + lm[9].y) / 2

        def ext(tip, pip):
            return math.hypot(lm[tip].x-lm[0].x, lm[tip].y-lm[0].y) > \
                   math.hypot(lm[pip].x-lm[0].x, lm[pip].y-lm[0].y) * 1.05

        idx_e = ext(8, 6); mid_e = ext(12, 10); ring_e = ext(16, 14); pky_e = ext(20, 18)
        ext_count = sum([idx_e, mid_e, ring_e, pky_e])

        # 拇指食指捏合
        pinch_dist = math.hypot(lm[4].x-lm[8].x, lm[4].y-lm[8].y)

        fist  = ext_count == 0
        opn   = ext_count >= 3
        pnt   = idx_e and not mid_e and not ring_e and not pky_e
        pnch  = pinch_dist < 0.05 and not fist

        # 手部朝向：从手腕(0)到中指根部(9)的向量 = 手掌指向
        dx = lm[9].x - lm[0].x
        dy = lm[9].y - lm[0].y
        # 食指伸出时，用食指尖(8)的方向更精准
        if pnt:
            dx = lm[8].x - lm[0].x
            dy = lm[8].y - lm[0].y
        orient = math.atan2(dy, dx)

        return (palm_x, palm_y), fist, opn, pnt, pnch, ext_count, orient

    def _loop(self):
        while self.running:
            ret, frame = self.cap.read()
            if not ret: time.sleep(0.01); continue
            frame = cv2.flip(frame, 1)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = self._hands.process(rgb)

            left_data = None; right_data = None

            if results.multi_hand_landmarks and results.multi_handedness:
                for hand_lm, hand_handed in zip(results.multi_hand_landmarks, results.multi_handedness):
                    label = hand_handed.classification[0].label  # "Left" or "Right"
                    pos, fist, opn, pnt, pnch, fingers, orient = self._analyze_hand(hand_lm.landmark)
                    data = {"pos": pos, "fist": fist, "open": opn, "point": pnt, "pinch": pnch,
                            "fingers": fingers, "orient": orient}
                    if label == "Left":
                        left_data = data
                    else:
                        right_data = data

            with self.lock:
                # 左手
                if left_data:
                    px, py = left_data["pos"]
                    self._buf_l_x.append(px); self._buf_l_y.append(py)
                    if len(self._buf_l_x) > self._buf_size:
                        self._buf_l_x.pop(0); self._buf_l_y.pop(0)
                    mx = sorted(self._buf_l_x)[len(self._buf_l_x)//2]
                    my = sorted(self._buf_l_y)[len(self._buf_l_y)//2]
                    self._sx_l += (mx - self._sx_l) * self._alpha
                    self._sy_l += (my - self._sy_l) * self._alpha
                    # 朝向平滑（cos/sin 分量）
                    o = left_data["orient"]
                    self._or_l_cos += (math.cos(o) - self._or_l_cos) * self._or_alpha
                    self._or_l_sin += (math.sin(o) - self._or_l_sin) * self._or_alpha
                    smooth_o_l = math.atan2(self._or_l_sin, self._or_l_cos)
                    self.left = {**left_data, "pos": (self._sx_l, self._sy_l),
                                 "orient": smooth_o_l, "detected": True}
                    self._lost_l = 0
                else:
                    self._lost_l += 1
                    if self._lost_l > 15:
                        self.left["detected"] = False
                        self._buf_l_x.clear(); self._buf_l_y.clear()

                # 右手
                if right_data:
                    px, py = right_data["pos"]
                    self._buf_r_x.append(px); self._buf_r_y.append(py)
                    if len(self._buf_r_x) > self._buf_size:
                        self._buf_r_x.pop(0); self._buf_r_y.pop(0)
                    mx = sorted(self._buf_r_x)[len(self._buf_r_x)//2]
                    my = sorted(self._buf_r_y)[len(self._buf_r_y)//2]
                    self._sx_r += (mx - self._sx_r) * self._alpha
                    self._sy_r += (my - self._sy_r) * self._alpha
                    o = right_data["orient"]
                    self._or_r_cos += (math.cos(o) - self._or_r_cos) * self._or_alpha
                    self._or_r_sin += (math.sin(o) - self._or_r_sin) * self._or_alpha
                    smooth_o_r = math.atan2(self._or_r_sin, self._or_r_cos)
                    self.right = {**right_data, "pos": (self._sx_r, self._sy_r),
                                  "orient": smooth_o_r, "detected": True}
                    self._lost_r = 0
                else:
                    self._lost_r += 1
                    if self._lost_r > 15:
                        self.right["detected"] = False
                        self._buf_r_x.clear(); self._buf_r_y.clear()

                small = cv2.resize(frame, (200, 150))
                self.frame_small = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)

            time.sleep(0.005)

    def get_state(self):
        with self.lock:
            return {
                "left": dict(self.left),
                "right": dict(self.right),
                "frame": self.frame_small.copy() if self.frame_small is not None else None,
            }


# ========== 粒子 ==========

class Particle:
    __slots__ = ['x','y','vx','vy','size','life','max_life','color','grav','fade']
    def __init__(self, x, y, vx=0, vy=0, size=3, life=60, color=(255,255,255), grav=0, fade=True):
        self.x=x; self.y=y; self.vx=vx; self.vy=vy
        self.size=size; self.life=life; self.max_life=life
        self.color=color; self.grav=grav; self.fade=fade
    def update(self):
        self.x += self.vx; self.y += self.vy
        self.vy += self.grav; self.life -= 1
        return self.life > 0
    def draw(self, surface):
        a = self.life / self.max_life if self.fade else 1.0
        s = max(1, int(self.size * a))
        c = (int(self.color[0]*a), int(self.color[1]*a), int(self.color[2]*a))
        pygame.draw.circle(surface, c, (int(self.x), int(self.y)), s)

class CometTrail(Particle):
    def __init__(self, x, y, vx, vy, color=None):
        c = color or random.choice([(120,200,255),(180,220,255),(220,240,255)])
        super().__init__(x, y, vx+random.uniform(-.5,.5), vy+random.uniform(-.5,.5),
                         size=random.uniform(2,5), life=random.randint(20,40), color=c)
    def update(self):
        self.size *= 0.95; self.vx *= .96; self.vy *= .96
        return super().update()

class Spark(Particle):
    def __init__(self, x, y, color=(255,200,100)):
        a = random.uniform(0, math.pi*2); sp = random.uniform(2, 8)
        super().__init__(x, y, math.cos(a)*sp, math.sin(a)*sp,
                         size=random.uniform(2,5), life=random.randint(15,35), color=color)
    def update(self):
        self.vx *= .94; self.vy *= .94; self.size *= .97
        return super().update()

class Explosion(Particle):
    def __init__(self, x, y):
        a = random.uniform(0, math.pi*2); sp = random.uniform(3, 14)
        c = random.choice([(255,240,150),(255,180,80),(255,100,40),(255,60,80),(220,120,255)])
        super().__init__(x, y, math.cos(a)*sp, math.sin(a)*sp,
                         size=random.uniform(3,9), life=random.randint(25,60), color=c)
    def update(self):
        self.vx *= .96; self.vy *= .96; self.size *= .97
        return super().update()

class GravityWave:
    def __init__(self, x, y, color=(120,200,255), max_r=260, speed=6):
        self.x=x; self.y=y; self.r=8; self.max_r=max_r; self.speed=speed
        self.color = color
    def update(self):
        self.r += self.speed
        return self.r < self.max_r
    def draw(self, surface):
        f = 1 - self.r/self.max_r
        c = (int(self.color[0]*f), int(self.color[1]*f), int(self.color[2]*f))
        if f > 0:
            pygame.draw.circle(surface, c, (int(self.x), int(self.y)), int(self.r), 3)
            inner_c = (min(255,c[0]+40), min(255,c[1]+40), min(255,c[2]+40))
            pygame.draw.circle(surface, inner_c, (int(self.x), int(self.y)), max(1, int(self.r*0.85)), 1)


# ========== 攻击/技能 ==========

class Bullet:
    def __init__(self, x, y, angle, speed=14, damage=10, color=(120,230,255), size=5):
        self.x=x; self.y=y
        self.vx=math.cos(angle)*speed; self.vy=math.sin(angle)*speed
        self.damage=damage; self.color=color; self.size=size
        self.life=80; self.angle=angle
    def update(self):
        self.x += self.vx; self.y += self.vy; self.life -= 1
        return self.life > 0 and -50 < self.x < WIDTH+50 and -50 < self.y < HEIGHT+50
    def draw(self, surface):
        # 子弹尾迹
        for i in range(3):
            t = i + 1
            cx = int(self.x - self.vx*0.3*t)
            cy = int(self.y - self.vy*0.3*t)
            r = max(1, self.size - i)
            c = (self.color[0]//(t+1), self.color[1]//(t+1), self.color[2]//(t+1))
            pygame.draw.circle(surface, c, (cx, cy), r)
        pygame.draw.circle(surface, self.color, (int(self.x), int(self.y)), self.size)
        pygame.draw.circle(surface, (255,255,255), (int(self.x), int(self.y)), max(1,self.size-2))
    def collides(self, x, y, r):
        return math.hypot(self.x-x, self.y-y) < r+self.size

class HomingMissile:
    def __init__(self, x, y, angle, target_provider):
        self.x=x; self.y=y
        self.vx=math.cos(angle)*5; self.vy=math.sin(angle)*5
        self.angle=angle
        self.target_provider = target_provider  # 函数返回 (tx, ty) or None
        self.damage=25; self.life=180; self.size=6
        self.turn_speed = 0.12
        self.max_speed = 11
        self.trail_timer = 0
    def update(self):
        target = self.target_provider()
        if target:
            tx, ty = target
            target_angle = math.atan2(ty-self.y, tx-self.x)
            diff = (target_angle - self.angle + math.pi) % (2*math.pi) - math.pi
            self.angle += max(-self.turn_speed, min(self.turn_speed, diff))
        # 加速
        cur_sp = math.hypot(self.vx, self.vy)
        cur_sp = min(self.max_speed, cur_sp + 0.3)
        self.vx = math.cos(self.angle)*cur_sp
        self.vy = math.sin(self.angle)*cur_sp
        self.x += self.vx; self.y += self.vy; self.life -= 1
        self.trail_timer += 1
        return self.life > 0 and -50 < self.x < WIDTH+50 and -50 < self.y < HEIGHT+50
    def draw(self, surface):
        # 火焰尾
        bx = self.x - math.cos(self.angle)*10
        by = self.y - math.sin(self.angle)*10
        pygame.draw.circle(surface, (255,180,80), (int(bx), int(by)), 5)
        pygame.draw.circle(surface, (255,80,40), (int(bx), int(by)), 3)
        # 弹体
        pts = []
        for da in [0, 2.6, -2.6]:
            a = self.angle + da
            r = 9 if da == 0 else 5
            pts.append((self.x+math.cos(a)*r, self.y+math.sin(a)*r))
        pygame.draw.polygon(surface, (255,200,100), pts)
        pygame.draw.polygon(surface, (255,255,200), pts, 1)
    def collides(self, x, y, r):
        return math.hypot(self.x-x, self.y-y) < r+self.size

class LaserBeam:
    """从飞船指向右手方向的高伤光束"""
    def __init__(self):
        self.x1=0; self.y1=0; self.x2=0; self.y2=0
        self.angle = 0
        self.damage=2  # 每帧
        self.life=15; self.max_life=15
        self.width=12
        self.charge = 0  # 持续时间累计
    def update_aim(self, x1, y1, angle):
        self.x1=x1; self.y1=y1
        self.angle = angle
        self.x2 = x1 + math.cos(angle)*1500
        self.y2 = y1 + math.sin(angle)*1500
        self.life = self.max_life
        self.charge += 1
    def tick(self):
        self.life -= 1
        return self.life > 0
    def draw(self, surface):
        f = self.life / self.max_life
        intensity = min(1.0, 0.5 + self.charge*0.02)
        w = max(2, int(self.width * f * intensity))
        # 多层光晕
        c_outer = (int(80*intensity), int(40*intensity), int(160*intensity))
        c_mid   = (int(180*intensity), int(80*intensity), int(220*intensity))
        c_in    = (int(255*intensity), int(180*intensity), int(255*intensity))
        pygame.draw.line(surface, c_outer, (self.x1,self.y1), (self.x2,self.y2), w+10)
        pygame.draw.line(surface, c_mid,   (self.x1,self.y1), (self.x2,self.y2), w+5)
        pygame.draw.line(surface, c_in,    (self.x1,self.y1), (self.x2,self.y2), w)
        pygame.draw.line(surface, (255,255,255), (self.x1,self.y1), (self.x2,self.y2), max(1, w-4))
    def hit_test(self, x, y, r):
        dx, dy = self.x2-self.x1, self.y2-self.y1
        L2 = dx*dx + dy*dy
        if L2 < 1: return False
        t = max(0, min(1, ((x-self.x1)*dx + (y-self.y1)*dy)/L2))
        px, py = self.x1+t*dx, self.y1+t*dy
        return math.hypot(px-x, py-y) < r + self.width

class BlackHole:
    """终极技能：吞噬一切，对范围内造成持续伤害"""
    def __init__(self, x, y):
        self.x=x; self.y=y
        self.r=0; self.max_r=180
        self.life=240; self.max_life=240
        self.angle=0
        self.particles = []
        self.damage_radius = 250
    def update(self):
        self.angle += 0.1
        self.r = min(self.max_r, self.r + 8) if self.life > 60 else max(0, self.r - 5)
        self.life -= 1
        for _ in range(2):
            a = random.uniform(0, math.pi*2)
            r0 = random.uniform(self.damage_radius, self.damage_radius+50)
            self.particles.append({"x": self.x+math.cos(a)*r0, "y": self.y+math.sin(a)*r0,
                                   "a": a, "r": r0, "life": 40})
        for p in self.particles[:]:
            p["a"] += 0.15
            p["r"] -= 4
            p["life"] -= 1
            p["x"] = self.x + math.cos(p["a"])*p["r"]
            p["y"] = self.y + math.sin(p["a"])*p["r"]
            if p["life"] <= 0 or p["r"] < 5: self.particles.remove(p)
        return self.life > 0
    def draw(self, surface):
        # 吸积盘粒子
        for p in self.particles:
            f = p["life"]/40
            c = (int(180*f), int(60*f), int(200*f))
            pygame.draw.circle(surface, c, (int(p["x"]), int(p["y"])), 2)
        # 黑洞中心
        if self.r > 0:
            pygame.draw.circle(surface, (180,80,200), (int(self.x), int(self.y)), int(self.r*1.1), 3)
            pygame.draw.circle(surface, (60,30,80), (int(self.x), int(self.y)), int(self.r))
            pygame.draw.circle(surface, (10,5,20), (int(self.x), int(self.y)), int(self.r*0.85))
            # 爱因斯坦环
            ring_r = int(self.r * (0.95 + 0.05 * math.sin(self.angle*3)))
            pygame.draw.circle(surface, (200,150,255), (int(self.x), int(self.y)), ring_r, 2)
    def affects(self, x, y):
        return math.hypot(self.x-x, self.y-y) < self.damage_radius
    def pull(self, obj, strength=2):
        dx = self.x - obj.x; dy = self.y - obj.y
        d = math.hypot(dx, dy)
        if d > 5 and d < self.damage_radius:
            f = (1 - d/self.damage_radius) * strength
            obj.x += dx/d * f
            obj.y += dy/d * f

class Shockwave:
    """护盾爆开 / boss 出场冲击波"""
    def __init__(self, x, y, max_r=400, color=(120,255,200), speed=12):
        self.x=x; self.y=y; self.r=10; self.max_r=max_r; self.speed=speed
        self.color=color
    def update(self):
        self.r += self.speed
        return self.r < self.max_r
    def draw(self, surface):
        f = 1 - self.r/self.max_r
        if f > 0:
            c = (int(self.color[0]*f), int(self.color[1]*f), int(self.color[2]*f))
            pygame.draw.circle(surface, c, (int(self.x), int(self.y)), int(self.r), max(1, int(5*f)))


# ========== 游戏对象 ==========

class EnergyStar:
    def __init__(self):
        self.x = random.randint(80, WIDTH-80)
        self.y = random.randint(80, HEIGHT-120)
        self.size = random.randint(11, 15)
        self.pulse = random.uniform(0, math.pi*2)
        self.angle = random.uniform(0, math.pi*2)
        self.attracted = False; self.attract_speed = 0
        self.color = random.choice([GOLD, (255,180,80), (255,220,120)])
    def update(self, attract_pos=None):
        self.pulse += .08; self.angle += .025
        if attract_pos and self.attracted:
            dx, dy = attract_pos[0]-self.x, attract_pos[1]-self.y
            d = math.hypot(dx, dy)
            if d > 5:
                self.attract_speed = min(self.attract_speed+.4, 10)
                self.x += dx/d*self.attract_speed; self.y += dy/d*self.attract_speed
        else:
            self.attract_speed = 0
    def draw(self, surface):
        s = self.size + math.sin(self.pulse)*2.5
        # 外辉光
        for i in range(3):
            r = int(s * (1.8 + i*0.4))
            a = 60 - i*20
            glow = pygame.Surface((r*2, r*2), pygame.SRCALPHA)
            pygame.draw.circle(glow, (*self.color, a), (r, r), r)
            surface.blit(glow, (int(self.x-r), int(self.y-r)))
        # 星形
        pts = []
        for i in range(10):
            a = self.angle + i*math.pi/5
            r = s if i%2==0 else s*.4
            pts.append((self.x+math.cos(a)*r, self.y+math.sin(a)*r))
        pygame.draw.polygon(surface, self.color, pts)
        pygame.draw.polygon(surface, (255,255,200), pts, 1)
    def collides(self, x, y, r=30):
        return math.hypot(self.x-x, self.y-y) < r+self.size

class Meteorite:
    def __init__(self, level=1, big=False):
        side = random.choice(["top","bottom","left","right"])
        spd = random.uniform(1.4, 2.5+level*0.35)
        if side=="top":    self.x, self.y, self.vx, self.vy = random.randint(0,WIDTH), -30, random.uniform(-1.2,1.2), spd
        elif side=="bottom": self.x, self.y, self.vx, self.vy = random.randint(0,WIDTH), HEIGHT+30, random.uniform(-1.2,1.2), -spd
        elif side=="left":   self.x, self.y, self.vx, self.vy = -30, random.randint(0,HEIGHT), spd, random.uniform(-1.2,1.2)
        else:                self.x, self.y, self.vx, self.vy = WIDTH+30, random.randint(0,HEIGHT), -spd, random.uniform(-1.2,1.2)
        self.big = big
        self.size = random.randint(28, 42) if big else random.randint(13, 22)
        self.angle = random.uniform(0, math.pi*2)
        self.rot_speed = random.uniform(.02, .06)
        # 颜色（岩石质感）
        base = random.choice([(110,80,60),(140,90,70),(80,70,90),(90,110,140)])
        self.base_color = base
        self.shape = [random.uniform(.7, 1.3) for _ in range(10)]
        self.hp = (60 if big else 20) + level*5
        self.max_hp = self.hp
        self.hit_flash = 0
    def take_damage(self, dmg):
        self.hp -= dmg
        self.hit_flash = 6
        return self.hp <= 0
    def update(self):
        self.x += self.vx; self.y += self.vy; self.angle += self.rot_speed
        if self.hit_flash > 0: self.hit_flash -= 1
        m = 100; return -m < self.x < WIDTH+m and -m < self.y < HEIGHT+m
    def draw(self, surface):
        pts_outer = []; pts_inner = []
        for i in range(10):
            a = self.angle + i*math.pi/5
            r_o = self.size*self.shape[i]
            r_i = r_o * 0.6
            pts_outer.append((self.x+math.cos(a)*r_o, self.y+math.sin(a)*r_o))
            pts_inner.append((self.x+math.cos(a)*r_i, self.y+math.sin(a)*r_i))
        col = (255,255,255) if self.hit_flash > 0 else self.base_color
        light = (min(255,col[0]+50), min(255,col[1]+45), min(255,col[2]+40))
        dark  = (max(0,col[0]-30), max(0,col[1]-25), max(0,col[2]-20))
        pygame.draw.polygon(surface, dark, pts_outer)
        pygame.draw.polygon(surface, col, pts_inner)
        pygame.draw.polygon(surface, light, pts_outer, 2)
        if self.hp < self.max_hp:
            bw = int(self.size*1.6); bh = 4
            x = int(self.x - bw//2); y = int(self.y - self.size - 10)
            pygame.draw.rect(surface, (40,0,0), (x, y, bw, bh))
            pygame.draw.rect(surface, (255,80,80), (x, y, int(bw*self.hp/self.max_hp), bh))
    def collides(self, x, y, r=20):
        return math.hypot(self.x-x, self.y-y) < r+self.size


class Boss:
    """多阶段 BOSS"""
    def __init__(self, level):
        self.x = WIDTH//2; self.y = -120
        self.target_y = 150
        self.size = 90
        self.angle = 0
        self.max_hp = 350 + level*100
        self.hp = self.max_hp
        self.level = level
        self.phase = "enter"  # enter -> phase1 -> phase2 -> phase3 -> dying
        self.attack_timer = 0
        self.move_t = 0
        self.hit_flash = 0
        self.entered = False
        self.shield_active = False
        self.shield_hp = 0
        self.shield_max = 100
        self.rage_mode = False
        # 视觉
        self.core_pulse = 0
        self.spike_rot = 0
    def take_damage(self, dmg, ignore_shield=False):
        if self.shield_active and not ignore_shield:
            self.shield_hp -= dmg
            self.hit_flash = 5
            if self.shield_hp <= 0:
                self.shield_active = False
            return False
        self.hp -= dmg
        self.hit_flash = 5
        if self.hp <= 0:
            self.phase = "dying"
            return True
        if self.hp < self.max_hp * 0.3 and not self.rage_mode:
            self.rage_mode = True
        if self.hp < self.max_hp * 0.6 and self.phase == "phase1":
            self.phase = "phase2"
            self.shield_active = True; self.shield_hp = self.shield_max
        if self.hp < self.max_hp * 0.3 and self.phase == "phase2":
            self.phase = "phase3"
        return False
    def update(self, ship_x, ship_y):
        self.angle += .015
        self.spike_rot += .04
        self.core_pulse += .08
        if self.hit_flash > 0: self.hit_flash -= 1
        attacks = []

        if self.phase == "enter":
            self.y += (self.target_y - self.y) * .04
            if abs(self.y - self.target_y) < 2:
                self.phase = "phase1"
                self.entered = True
                attacks.append(("shockwave", self.x, self.y))
        elif self.phase == "phase1":
            self.move_t += .015
            self.x = WIDTH//2 + math.sin(self.move_t)*350
            self.y = 150 + math.sin(self.move_t*1.7)*30
            self.attack_timer += 1
            if self.attack_timer % 70 == 0:
                # 8 方向螺旋
                for i in range(10):
                    a = i*math.pi*2/10 + self.angle*3
                    attacks.append(("bullet", self.x, self.y, a, 5, 12, (255,80,80)))
            if self.attack_timer % 45 == 25:
                # 3 连瞄准弹
                a = math.atan2(ship_y-self.y, ship_x-self.x)
                for da in [-.18, 0, .18]:
                    attacks.append(("bullet", self.x, self.y, a+da, 7, 12, (255,160,60)))
        elif self.phase == "phase2":
            self.move_t += .025
            self.x = WIDTH//2 + math.sin(self.move_t)*420
            self.y = 130 + math.cos(self.move_t*1.3)*40
            self.attack_timer += 1
            if self.attack_timer % 50 == 0:
                # 旋转激光预警 + 多波散射
                for i in range(16):
                    a = i*math.pi*2/16 + self.angle*5
                    attacks.append(("bullet", self.x, self.y, a, 5, 14, (255,80,180)))
            if self.attack_timer % 90 == 45:
                # 召唤陨石
                attacks.append(("summon_meteor",))
        elif self.phase == "phase3":
            self.move_t += .035
            self.x = WIDTH//2 + math.sin(self.move_t)*500
            self.y = 150 + math.sin(self.move_t*2.3)*60
            self.attack_timer += 1
            if self.attack_timer % 35 == 0:
                # 狂怒：双旋转 + 瞄准
                for i in range(6):
                    a = i*math.pi*2/6 + self.angle*4
                    attacks.append(("bullet", self.x, self.y, a, 7, 16, (255,40,80)))
                a = math.atan2(ship_y-self.y, ship_x-self.x)
                for da in [-.25, 0, .25]:
                    attacks.append(("bullet", self.x, self.y, a+da, 9, 16, (255,200,80)))
        return attacks
    def draw(self, surface):
        col = (255,255,255) if self.hit_flash > 0 else (180, 50, 220)
        if self.rage_mode and self.hit_flash <= 0: col = (220, 40, 80)
        # 外圈光晕
        for i in range(4):
            r = int(self.size + 20 + i*8 + math.sin(self.core_pulse)*4)
            a = 30 - i*7
            glow = pygame.Surface((r*2, r*2), pygame.SRCALPHA)
            pygame.draw.circle(glow, (*col, a), (r, r), r)
            surface.blit(glow, (int(self.x-r), int(self.y-r)))
        # 主体外环
        pygame.draw.circle(surface, (40, 0, 60), (int(self.x), int(self.y)), self.size+12)
        pygame.draw.circle(surface, col, (int(self.x), int(self.y)), self.size, 5)
        # 旋转尖刺
        spike_count = 8 if self.phase in ("phase2","phase3") else 6
        for i in range(spike_count):
            a = self.spike_rot + i*math.pi*2/spike_count
            x1 = self.x + math.cos(a)*self.size*.5
            y1 = self.y + math.sin(a)*self.size*.5
            x2 = self.x + math.cos(a)*self.size*1.25
            y2 = self.y + math.sin(a)*self.size*1.25
            pygame.draw.line(surface, col, (x1, y1), (x2, y2), 6)
            pygame.draw.line(surface, (255,200,255), (x1, y1), (x2, y2), 2)
        # 内部齿轮纹
        for i in range(12):
            a = -self.spike_rot*1.5 + i*math.pi/6
            r1 = self.size*.55
            r2 = self.size*.7
            pygame.draw.line(surface, (100,30,160),
                (self.x+math.cos(a)*r1, self.y+math.sin(a)*r1),
                (self.x+math.cos(a)*r2, self.y+math.sin(a)*r2), 3)
        # 核心
        pulse_r = 24 + math.sin(self.core_pulse)*4
        core_col = (255, 60, 200) if self.rage_mode else (255, 100, 220)
        if self.hit_flash > 0: core_col = (255,255,255)
        pygame.draw.circle(surface, core_col, (int(self.x), int(self.y)), int(pulse_r))
        pygame.draw.circle(surface, (255, 220, 255), (int(self.x), int(self.y)), int(pulse_r*.6))
        pygame.draw.circle(surface, (255,255,255), (int(self.x), int(self.y)), int(pulse_r*.3))
        # 眼睛
        eye_x = int(self.x + math.cos(self.angle*2)*10)
        eye_y = int(self.y + math.sin(self.angle*2)*10)
        eye_col = (255, 30, 30) if not self.rage_mode else (255, 240, 80)
        pygame.draw.circle(surface, eye_col, (eye_x, eye_y), 6)
        pygame.draw.circle(surface, (255,255,255), (eye_x, eye_y), 2)
        # 护盾
        if self.shield_active:
            sf = self.shield_hp / self.shield_max
            shield_r = int(self.size + 30 + math.sin(self.core_pulse*2)*5)
            shield_col = (int(80*sf+60), int(180*sf+50), int(255*sf))
            pygame.draw.circle(surface, shield_col, (int(self.x), int(self.y)), shield_r, 3)
            for i in range(8):
                a = self.angle*2 + i*math.pi/4
                px = self.x + math.cos(a)*shield_r
                py = self.y + math.sin(a)*shield_r
                pygame.draw.circle(surface, (200,230,255), (int(px), int(py)), 4)
    def draw_hp_bar(self, surface):
        bw = WIDTH - 240; bh = 18
        x, y = 120, 70
        # 边框
        pygame.draw.rect(surface, (40, 0, 0), (x-4, y-4, bw+8, bh+8))
        pygame.draw.rect(surface, (60, 20, 30), (x, y, bw, bh))
        ratio = max(0, self.hp / self.max_hp)
        if ratio > 0.6:   bar_col = (200, 30, 60)
        elif ratio > 0.3: bar_col = (220, 100, 40)
        else:             bar_col = (255, 40, 40)
        draw_gradient_rect(surface, (x, y, int(bw*ratio), bh),
                          (max(0,bar_col[0]-50), max(0,bar_col[1]-30), max(0,bar_col[2]-30)), bar_col, vertical=True)
        pygame.draw.rect(surface, (255, 200, 200), (x, y, bw, bh), 2)
        # 护盾条
        if self.shield_active:
            sb_y = y + bh + 4
            sb_h = 6
            sf = self.shield_hp / self.shield_max
            pygame.draw.rect(surface, (10, 30, 60), (x, sb_y, bw, sb_h))
            pygame.draw.rect(surface, (80, 180, 255), (x, sb_y, int(bw*sf), sb_h))
        # 标签
        phase_name = {"phase1":"第一阶段","phase2":"第二阶段","phase3":"第三阶段","dying":"濒死"}.get(self.phase, "")
        rage = "  狂怒!" if self.rage_mode else ""
        label = render_text(f"BOSS Lv.{self.level}  {phase_name}{rage}    生命 {max(0,int(self.hp))}/{self.max_hp}",
                            font_med, (255, 200, 200), glow=(180,40,80))
        surface.blit(label, (x-4, y - 38))
    def collides_ship(self, x, y, r=20):
        return math.hypot(self.x-x, self.y-y) < r + self.size


class Spaceship:
    def __init__(self):
        self.x = WIDTH//2; self.y = HEIGHT//2
        self.size = 22
        self.angle = -math.pi/2  # 飞船朝向 = 右手瞄准方向
        self.shield_active = False; self.shield_t = 0; self.invincible = 0
        self.max_hp = 100
        self.hp = 100
        self.hit_flash = 0
        self.fire_cd = 0
        self.thruster_t = 0
        self.energy = 100; self.max_energy = 100  # 通用法力
    def update(self, tx, ty, aim_angle):
        self.x += (tx-self.x)*.32; self.y += (ty-self.y)*.32
        # 朝向跟随瞄准（如果右手在），否则跟随移动方向
        self.angle = aim_angle
        if self.invincible > 0: self.invincible -= 1
        if self.hit_flash > 0: self.hit_flash -= 1
        if self.fire_cd > 0: self.fire_cd -= 1
        if self.shield_active:
            self.shield_t -= 1
            if self.shield_t <= 0: self.shield_active = False
        self.thruster_t += 0.3
        # 缓慢回能
        if self.energy < self.max_energy:
            self.energy = min(self.max_energy, self.energy + 0.25)
    def take_damage(self, dmg):
        if self.invincible > 0 or self.shield_active: return False
        self.hp -= dmg
        self.hit_flash = 8
        self.invincible = 30
        return self.hp <= 0
    def heal(self, amt):
        self.hp = min(self.max_hp, self.hp + amt)
    def use_energy(self, amt):
        if self.energy >= amt:
            self.energy -= amt; return True
        return False
    def fire(self, double=False):
        if self.fire_cd > 0: return []
        self.fire_cd = 8
        bullets = []
        nose_x = self.x + math.cos(self.angle)*22
        nose_y = self.y + math.sin(self.angle)*22
        if double:
            for off in [-8, 8]:
                px = self.x + math.cos(self.angle+math.pi/2)*off
                py = self.y + math.sin(self.angle+math.pi/2)*off
                bullets.append(Bullet(px, py, self.angle, 16, 8))
        else:
            bullets.append(Bullet(nose_x, nose_y, self.angle, 16, 12))
        return bullets
    def activate_shield(self, duration=180):
        self.shield_active = True; self.shield_t = duration
    def draw(self, surface):
        if self.invincible > 0 and (self.invincible//4)%2 == 0: return
        # 引擎尾焰（在飞船反方向）
        eng_x = self.x - math.cos(self.angle)*self.size*1.2
        eng_y = self.y - math.sin(self.angle)*self.size*1.2
        flame_len = 18 + math.sin(self.thruster_t)*4
        for i in range(3):
            t = i / 3
            r = int(8*(1-t))
            a = 200 - i*60
            fl = pygame.Surface((r*2, r*2), pygame.SRCALPHA)
            pygame.draw.circle(fl, (255, 150, 50, a), (r, r), r)
            cx = int(eng_x - math.cos(self.angle)*flame_len*t)
            cy = int(eng_y - math.sin(self.angle)*flame_len*t)
            surface.blit(fl, (cx-r, cy-r))
        # 飞船三角主体
        s = self.size
        nose = (self.x+math.cos(self.angle)*s*1.8,           self.y+math.sin(self.angle)*s*1.8)
        l1   = (self.x+math.cos(self.angle+2.4)*s,            self.y+math.sin(self.angle+2.4)*s)
        l2   = (self.x+math.cos(self.angle-2.4)*s,            self.y+math.sin(self.angle-2.4)*s)
        back = (self.x-math.cos(self.angle)*s*0.6,            self.y-math.sin(self.angle)*s*0.6)

        body_col = (255,255,255) if self.hit_flash > 0 else (110, 200, 255)
        edge_col = (200, 240, 255)
        pygame.draw.polygon(surface, body_col, [nose, l1, back, l2])
        pygame.draw.polygon(surface, edge_col, [nose, l1, back, l2], 2)

        # 中央驾驶舱
        cock_x = self.x + math.cos(self.angle)*s*0.4
        cock_y = self.y + math.sin(self.angle)*s*0.4
        pygame.draw.circle(surface, (40, 80, 140), (int(cock_x), int(cock_y)), 6)
        pygame.draw.circle(surface, (160, 230, 255), (int(cock_x), int(cock_y)), 4)

        # 翼尖灯
        for tip in [l1, l2]:
            blink = (self.thruster_t * 2) % (math.pi*2)
            if math.sin(blink) > 0:
                pygame.draw.circle(surface, (255, 150, 150), (int(tip[0]), int(tip[1])), 3)

        # 护盾
        if self.shield_active:
            sf = max(0, self.shield_t / 180)
            sr = int(s*2 + math.sin(self.thruster_t*1.5)*3)
            shield_col = (int(60+100*sf), int(220*sf+30), int(200*sf+50))
            for w in [4, 2]:
                pygame.draw.circle(surface, shield_col, (int(self.x), int(self.y)), sr+w*2, w)
            for i in range(8):
                a = self.thruster_t + i*math.pi/4
                px = self.x + math.cos(a)*sr
                py = self.y + math.sin(a)*sr
                pygame.draw.circle(surface, (200,255,255), (int(px), int(py)), 3)


# ========== 背景 ==========

class Planet:
    def __init__(self, x, y, r, color1, color2):
        self.x=x; self.y=y; self.r=r
        self.surf = pygame.Surface((r*2, r*2), pygame.SRCALPHA)
        # 渐变球面
        for i in range(r, 0, -1):
            t = 1 - i/r
            c = (int(color1[0]*(1-t)+color2[0]*t),
                 int(color1[1]*(1-t)+color2[1]*t),
                 int(color1[2]*(1-t)+color2[2]*t),
                 200)
            pygame.draw.circle(self.surf, c, (r-int(r*0.2), r-int(r*0.2)), i)
        # 大气层
        atmo = pygame.Surface((r*2+20, r*2+20), pygame.SRCALPHA)
        for i in range(8):
            pygame.draw.circle(atmo, (color2[0], color2[1], color2[2], 8),
                               (r+10, r+10), r+i)
        self.atmo = atmo
        self.t = random.uniform(0, math.pi*2)
        self.drift = random.uniform(-.05, .05)
    def update(self):
        self.t += 0.003
        self.x += self.drift
        if self.x < -self.r*2: self.x = WIDTH + self.r
        if self.x > WIDTH + self.r*2: self.x = -self.r
    def draw(self, surface):
        surface.blit(self.atmo, (int(self.x-self.r-10), int(self.y-self.r-10)))
        surface.blit(self.surf, (int(self.x-self.r), int(self.y-self.r)))

class Background:
    def __init__(self):
        # 三层视差星
        self.stars_far = [{'x':random.randint(0,WIDTH),'y':random.randint(0,HEIGHT),
                           'b':random.randint(50,140),'t':random.uniform(0,math.pi*2),'s':1, 'p':.05}
                          for _ in range(180)]
        self.stars_mid = [{'x':random.randint(0,WIDTH),'y':random.randint(0,HEIGHT),
                           'b':random.randint(140,220),'t':random.uniform(0,math.pi*2),'s':1, 'p':.15}
                          for _ in range(80)]
        self.stars_near = [{'x':random.randint(0,WIDTH),'y':random.randint(0,HEIGHT),
                            'b':random.randint(200,255),'t':random.uniform(0,math.pi*2),'s':2, 'p':.4}
                           for _ in range(30)]
        # 远处行星
        self.planets = [
            Planet(random.randint(WIDTH//6, WIDTH*5//6), random.randint(80, HEIGHT-200),
                   random.randint(50, 90),
                   *random.choice([
                       ((180,80,140),(80,30,90)),
                       ((100,150,200),(40,60,120)),
                       ((220,160,80),(140,80,40)),
                       ((100,200,180),(40,90,80)),
                   ]))
            for _ in range(2)
        ]
        # 星云块
        self.nebulae = []
        for _ in range(8):
            x = random.randint(0, WIDTH); y = random.randint(0, HEIGHT)
            r = random.randint(120, 220)
            c = random.choice([(80,30,140),(40,60,160),(140,40,100),(30,90,160)])
            surf = pygame.Surface((r*2, r*2), pygame.SRCALPHA)
            for i in range(r, 0, -2):
                pygame.draw.circle(surf, (*c, 12), (r, r), i)
            self.nebulae.append({'surf': surf, 'x': x, 'y': y, 'r': r,
                                 'vx': random.uniform(-.15,.15), 'vy': random.uniform(-.1,.1)})
        # 流星
        self.meteors = []
        # 网格闪烁
        self.t = 0

    def add_meteor(self):
        self.meteors.append({
            'x': random.randint(WIDTH//4, WIDTH*3//4),
            'y': -10,
            'vx': random.uniform(-3,3), 'vy': random.uniform(6,10),
            'life': 60, 'trail': []
        })

    def update(self):
        self.t += 0.01
        for s in self.stars_far + self.stars_mid + self.stars_near:
            s['t'] += .025
        for p in self.planets: p.update()
        for n in self.nebulae:
            n['x'] += n['vx']; n['y'] += n['vy']
            if n['x'] < -n['r']: n['x'] = WIDTH+n['r']
            if n['x'] > WIDTH+n['r']: n['x'] = -n['r']
            if n['y'] < -n['r']: n['y'] = HEIGHT+n['r']
            if n['y'] > HEIGHT+n['r']: n['y'] = -n['r']
        if random.random() < 0.01: self.add_meteor()
        for m in self.meteors[:]:
            m['trail'].append((m['x'], m['y']))
            if len(m['trail']) > 8: m['trail'].pop(0)
            m['x'] += m['vx']; m['y'] += m['vy']; m['life'] -= 1
            if m['y'] > HEIGHT+30 or m['life'] <= 0:
                self.meteors.remove(m)

    def draw(self, surface):
        # 渐变深空背景
        draw_gradient_rect(surface, (0,0,WIDTH,HEIGHT), (8,5,28), (15,5,40), vertical=True)
        # 星云
        for n in self.nebulae:
            surface.blit(n['surf'], (int(n['x']-n['r']), int(n['y']-n['r'])))
        # 远星
        for s in self.stars_far:
            b = max(20, min(180, int(s['b']*(0.5+0.5*math.sin(s['t'])))))
            pygame.draw.circle(surface, (b, b, min(255,b+30)), (s['x'], s['y']), s['s'])
        # 行星
        for p in self.planets: p.draw(surface)
        # 中星
        for s in self.stars_mid:
            b = max(80, min(230, int(s['b']*(0.5+0.5*math.sin(s['t'])))))
            pygame.draw.circle(surface, (b, b, min(255,b+20)), (s['x'], s['y']), s['s'])
        # 近星（带十字光）
        for s in self.stars_near:
            b = max(150, min(255, int(s['b']*(0.5+0.5*math.sin(s['t'])))))
            x, y = s['x'], s['y']
            pygame.draw.circle(surface, (b, b, b), (x, y), s['s'])
            if math.sin(s['t']) > 0.7:
                pygame.draw.line(surface, (b//2, b//2, b//2), (x-3, y), (x+3, y), 1)
                pygame.draw.line(surface, (b//2, b//2, b//2), (x, y-3), (x, y+3), 1)
        # 流星
        for m in self.meteors:
            for i, (tx, ty) in enumerate(m['trail']):
                a = i / max(1, len(m['trail']))
                pygame.draw.circle(surface, (int(255*a), int(220*a), int(180*a)),
                                   (int(tx), int(ty)), max(1, int(3*a)))
            pygame.draw.circle(surface, (255, 240, 200), (int(m['x']), int(m['y'])), 3)


class FloatText:
    def __init__(self, x, y, text, color=GOLD, big=False):
        self.x=x; self.y=y; self.text=text; self.color=color
        self.life=60; self.max_life=60; self.big=big
    def update(self):
        self.y -= 1.6; self.life -= 1; return self.life > 0
    def draw(self, surface):
        a = self.life/self.max_life
        c = (int(self.color[0]*a), int(self.color[1]*a), int(self.color[2]*a))
        font = font_large if self.big else font_med
        ts = render_text(self.text, font, c, glow=c)
        surface.blit(ts, (int(self.x)-ts.get_width()//2, int(self.y)))


# ========== 主游戏 ==========

def draw_hand_cursor(surface, x, y, color, label, detected, gesture_text=""):
    """绘制手部指针（用于左右手位置展示）"""
    if not detected:
        return
    # 外圈
    pygame.draw.circle(surface, color, (int(x), int(y)), 22, 2)
    pygame.draw.circle(surface, color, (int(x), int(y)), 30, 1)
    # 内点
    pygame.draw.circle(surface, color, (int(x), int(y)), 5)
    # 十字
    pygame.draw.line(surface, color, (x-12,y), (x-22,y), 2)
    pygame.draw.line(surface, color, (x+12,y), (x+22,y), 2)
    pygame.draw.line(surface, color, (x,y-12), (x,y-22), 2)
    pygame.draw.line(surface, color, (x,y+12), (x,y+22), 2)
    # 标签
    lbl = render_text(label, font_tiny, color, glow=color)
    surface.blit(lbl, (int(x)-lbl.get_width()//2, int(y)+30))
    if gesture_text:
        gt = render_text(gesture_text, font_tiny, WHITE, glow=color)
        surface.blit(gt, (int(x)-gt.get_width()//2, int(y)+48))


def show_start_screen(tracker):
    """华丽开场"""
    bg = Background()
    title_t = 0
    waiting = True
    while waiting:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                tracker.stop(); pygame.quit(); sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    tracker.stop(); pygame.quit(); sys.exit()
                if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                    waiting = False

        bg.update()
        bg.draw(screen)

        title_t += 0.04
        # 标题
        title = render_text("星河双手", font_huge, CYAN, glow=MAGENTA)
        sub   = render_text("太空粒子战斗", font_med, GOLD, glow=ORANGE)
        title_y = 80 + math.sin(title_t)*5
        screen.blit(title, (WIDTH//2-title.get_width()//2, int(title_y)))
        screen.blit(sub, (WIDTH//2-sub.get_width()//2, int(title_y) + 80))

        # 摄像头预览（带光框）
        state = tracker.get_state()
        cam = state["frame"]
        if cam is not None:
            surf = pygame.surfarray.make_surface(np.transpose(cam, (1,0,2)))
            big = pygame.transform.scale(surf, (400, 300))
            screen.blit(big, (WIDTH//2-200, 230))
            # 双层光框
            for w, c in [(4, MAGENTA), (2, CYAN)]:
                pygame.draw.rect(screen, c, (WIDTH//2-200-w, 230-w, 400+w*2, 300+w*2), w)
            # 在摄像头内显示双手位置
            for h, col, lbl in [(state["left"], CYAN, "L"), (state["right"], MAGENTA, "R")]:
                if h["detected"] and h["pos"]:
                    px = WIDTH//2-200 + int(h["pos"][0]*400)
                    py = 230 + int(h["pos"][1]*300)
                    pygame.draw.circle(screen, col, (px, py), 12, 2)
                    t = render_text(lbl, font_small, col)
                    screen.blit(t, (px-t.get_width()//2, py-30))

        # 状态
        l_det = state["left"]["detected"]
        r_det = state["right"]["detected"]
        status = "双手就位！" if (l_det and r_det) else \
                 ("请伸出右手" if l_det else ("请伸出左手" if r_det else "请伸出双手"))
        col = GREEN if (l_det and r_det) else GOLD
        st = render_text(status, font_med, col, glow=col)
        screen.blit(st, (WIDTH//2-st.get_width()//2, 555))

        hint_alpha = abs(math.sin(title_t*0.7))
        hint_col = (min(255, int(GOLD[0]*hint_alpha + 100)),
                    min(255, int(GOLD[1]*hint_alpha + 80)),
                    min(255, int(GOLD[2]*hint_alpha + 40)))
        hint = render_text("按 空格键 开始", font_med, hint_col, glow=GOLD)
        screen.blit(hint, (WIDTH//2-hint.get_width()//2, 600))

        # 控制说明（左右两栏）
        lc_x = 80
        rc_x = WIDTH - 80 - 380
        ctrl_y = 660

        left_lines = [
            ("左手 (摇杆，自动校准)", CYAN, font_med),
            ("从中心轻微移动 = 飞船移动", WHITE, font_small),
            ("握拳 = 重力波", (160,200,255), font_small),
            ("张开 = 能量护盾", GREEN, font_small),
        ]
        right_lines = [
            ("右手 (摇杆，自动校准)", MAGENTA, font_med),
            ("从中心轻微移动 = 控制方向", WHITE, font_small),
            ("食指指向 = 激光", PURPLE, font_small),
            ("捏合 = 追踪导弹", ORANGE, font_small),
        ]
        for i, (txt, col, f) in enumerate(left_lines):
            t = render_text(txt, f, col, glow=col)
            screen.blit(t, (lc_x, ctrl_y + i*22))
        for i, (txt, col, f) in enumerate(right_lines):
            t = render_text(txt, f, col, glow=col)
            screen.blit(t, (rc_x, ctrl_y + i*22))

        # 双拳合击：黑洞
        combo_y = ctrl_y + 100
        ct = render_text("双手握拳 = 黑洞 (消耗大量能量)",
                         font_small, (200,150,255), glow=PURPLE)
        screen.blit(ct, (WIDTH//2-ct.get_width()//2, combo_y))

        pygame.display.flip()
        clock.tick(60)


def main():
    tracker = HandTracker()
    tracker.start()

    show_start_screen(tracker)

    background = Background()
    ship = Spaceship()
    particles = []
    waves = []         # GravityWave
    shockwaves = []    # Shockwave
    float_texts = []
    energy_stars = []
    meteorites = []
    bullets = []
    boss_bullets = []
    missiles = []      # 追踪导弹
    laser = None
    black_holes = []
    boss = None
    boss_levels_done = set()

    score = 0; level = 1; combo = 0; combo_timer = 0
    game_over = False; frame_count = 0; spawn_timer = 0

    # 技能冷却
    cd_fist = 0      # 重力波
    cd_shield = 0
    cd_missile = 0
    cd_blackhole = 0
    cd_double_fire = 0  # 双拳爆射 cooldown

    # 时停（双拳可触发）
    time_slow_t = 0

    # 上一帧手势
    prev_left_fist = False
    prev_right_pinch = False
    prev_both_fist = False

    # 右手摇杆校准（瞄准）
    aim_center = None
    aim_sensitivity = 6.0
    aim_deadzone = 0.005
    aim_calib_buf = []
    aim_calib_t = 0

    # 左手摇杆校准（移动）
    move_center = None
    move_sensitivity = 5.0
    move_deadzone = 0.005
    move_calib_buf = []
    move_calib_t = 0
    # 飞船目标位置（左手控制方向，飞船按方向匀速漂移到目标）
    move_target_x = WIDTH // 2
    move_target_y = HEIGHT // 2

    # 前一帧位置（拖尾）
    prev_lx, prev_ly = WIDTH//2, HEIGHT//2

    for _ in range(5): energy_stars.append(EnergyStar())
    meteorites.append(Meteorite(level))

    running = True
    while running:
        frame_count += 1
        dt = clock.tick(60)
        time_factor = 0.35 if time_slow_t > 0 else 1.0
        if time_slow_t > 0: time_slow_t -= 1

        for event in pygame.event.get():
            if event.type == pygame.QUIT: running = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE: running = False
                if event.key == pygame.K_c:
                    # 重新校准双手中心
                    aim_center = None; aim_calib_buf.clear(); aim_calib_t = 0
                    move_center = None; move_calib_buf.clear(); move_calib_t = 0
                    float_texts.append(FloatText(WIDTH//2, HEIGHT//2-20, "重新校准中...", CYAN, big=True))
                if event.key == pygame.K_r:
                    particles.clear(); waves.clear(); shockwaves.clear()
                    float_texts.clear(); energy_stars.clear(); meteorites.clear()
                    bullets.clear(); boss_bullets.clear(); missiles.clear()
                    laser = None; black_holes.clear()
                    boss = None; boss_levels_done.clear()
                    score, level, combo = 0, 1, 0
                    game_over = False
                    ship = Spaceship()
                    cd_fist = cd_shield = cd_missile = cd_blackhole = cd_double_fire = 0
                    aim_center = None; aim_calib_buf.clear(); aim_calib_t = 0
                    move_center = None; move_calib_buf.clear(); move_calib_t = 0
                    move_target_x = WIDTH // 2; move_target_y = HEIGHT // 2
                    for _ in range(5): energy_stars.append(EnergyStar())

        state = tracker.get_state()
        L = state["left"]; R = state["right"]

        # 左手 = 校准摇杆移动（轻微移动 = 飞船朝该方向移动）
        if L["detected"] and L["pos"]:
            if move_center is None:
                # 校准
                move_calib_buf.append(L["pos"])
                move_calib_t += 1
                if move_calib_t >= 30:
                    cx = sum(p[0] for p in move_calib_buf) / len(move_calib_buf)
                    cy = sum(p[1] for p in move_calib_buf) / len(move_calib_buf)
                    move_center = (cx, cy)
                    move_calib_buf.clear()
                # 校准时不移动
                tx, ty = ship.x, ship.y
            else:
                ox = (L["pos"][0] - move_center[0]) * move_sensitivity
                oy = (L["pos"][1] - move_center[1]) * move_sensitivity
                mag = math.hypot(ox, oy)
                if mag > move_deadzone:
                    # 限制最大幅度，避免太快
                    if mag > 1.0:
                        ox /= mag; oy /= mag; mag = 1.0
                    # 飞船目标位置基于当前位置朝偏移方向移动
                    speed = 14 * mag  # 最大每帧 14 像素
                    move_target_x = max(40, min(WIDTH-40, ship.x + ox * speed * 4))
                    move_target_y = max(70, min(HEIGHT-110, ship.y + oy * speed * 4))
                tx = move_target_x; ty = move_target_y
        else:
            tx, ty = ship.x, ship.y

        # 右手 = 校准虚拟摇杆（高灵敏度，轻微移动即可控制方向）
        if R["detected"] and R["pos"]:
            ax = R["pos"][0] * WIDTH
            ay = R["pos"][1] * HEIGHT

            # 校准：第一次或按 C 后，采集 30 帧（0.5 秒）稳定位置作为中心
            if aim_center is None:
                aim_calib_buf.append(R["pos"])
                aim_calib_t += 1
                if aim_calib_t >= 30:
                    cx = sum(p[0] for p in aim_calib_buf) / len(aim_calib_buf)
                    cy = sum(p[1] for p in aim_calib_buf) / len(aim_calib_buf)
                    aim_center = (cx, cy)
                    aim_calib_buf.clear()
                    float_texts.append(FloatText(WIDTH//2, HEIGHT//2-20, "校准完成！", GREEN, big=True))
                aim_angle = ship.angle  # 校准期间保持
            else:
                ox = (R["pos"][0] - aim_center[0]) * aim_sensitivity
                oy = (R["pos"][1] - aim_center[1]) * aim_sensitivity
                if math.hypot(ox, oy) > aim_deadzone:
                    aim_angle = math.atan2(oy, ox)
                else:
                    aim_angle = ship.angle  # 死区内保持
        else:
            ax = ship.x; ay = ship.y
            aim_angle = ship.angle

        if not game_over:
            ship.update(tx, ty, aim_angle)

            # === 左手：移动 + 重力波 + 护盾 ===
            l_fist_pressed = L["detected"] and L["fist"] and not prev_left_fist
            l_open = L["detected"] and L["open"]
            both_fist = L["detected"] and R["detected"] and L["fist"] and R["fist"]

            # 重力波（左手握拳，需要消耗能量）
            if l_fist_pressed and cd_fist <= 0 and not both_fist and ship.use_energy(10):
                waves.append(GravityWave(ship.x, ship.y, color=(120,200,255), max_r=280, speed=8))
                for star in energy_stars:
                    if math.hypot(star.x-ship.x, star.y-ship.y) < 220: star.attracted = True
                for met in meteorites[:]:
                    if math.hypot(met.x-ship.x, met.y-ship.y) < 250:
                        if met.take_damage(20):
                            for _ in range(20): particles.append(Explosion(met.x, met.y))
                            score += 10
                            meteorites.remove(met)
                if boss and math.hypot(boss.x-ship.x, boss.y-ship.y) < 300:
                    boss.take_damage(15)
                cd_fist = 24
                for _ in range(25):
                    a = random.uniform(0, 2*math.pi); sp = random.uniform(2, 6)
                    particles.append(Particle(ship.x, ship.y, math.cos(a)*sp, math.sin(a)*sp,
                        random.uniform(2,4), random.randint(20,40), (120,200,255)))

            # 护盾（左手张开）
            if l_open and cd_shield <= 0 and not ship.shield_active and ship.use_energy(20):
                ship.activate_shield(180)
                cd_shield = 240
                for _ in range(30):
                    a = random.uniform(0, 2*math.pi)
                    particles.append(Particle(ship.x+math.cos(a)*40, ship.y+math.sin(a)*40,
                        math.cos(a)*2, math.sin(a)*2, random.uniform(3,5),
                        random.randint(25,45), (80,255,200)))

            # === 右手：自动射击 + 激光 + 导弹 ===
            r_point = R["detected"] and R["point"]
            r_pinch_pressed = R["detected"] and R["pinch"] and not prev_right_pinch
            r_open = R["detected"] and R["open"]

            # 自动射击（右手出现就射击；张开时双发）
            if R["detected"]:
                bullets.extend(ship.fire(double=r_open))

            # 激光（食指）
            if r_point and ship.use_energy(0.8):
                if laser is None:
                    laser = LaserBeam()
                laser.update_aim(ship.x, ship.y, aim_angle)
            else:
                if laser:
                    if not laser.tick():
                        laser = None

            # 追踪导弹（捏合）
            if r_pinch_pressed and cd_missile <= 0 and ship.use_energy(15):
                # 选目标：boss 优先，然后最近陨石
                def target_provider():
                    if boss and boss.entered: return (boss.x, boss.y)
                    if meteorites:
                        nearest = min(meteorites, key=lambda m: math.hypot(m.x-ship.x, m.y-ship.y))
                        return (nearest.x, nearest.y)
                    return None
                for off in [-0.4, 0, 0.4]:
                    missiles.append(HomingMissile(
                        ship.x + math.cos(aim_angle+math.pi/2)*8,
                        ship.y + math.sin(aim_angle+math.pi/2)*8,
                        aim_angle + off, target_provider))
                cd_missile = 90
                float_texts.append(FloatText(ship.x, ship.y-30, "导弹齐射！", ORANGE))

            # === 双手组合：双拳 -> 黑洞 ===
            if both_fist and not prev_both_fist and cd_blackhole <= 0 and ship.use_energy(60):
                # 黑洞放在两手中间（屏幕坐标）
                bx = (L["pos"][0] + R["pos"][0])/2 * WIDTH
                by = (L["pos"][1] + R["pos"][1])/2 * HEIGHT
                black_holes.append(BlackHole(bx, by))
                shockwaves.append(Shockwave(bx, by, max_r=500, color=(180,80,220), speed=10))
                cd_blackhole = 360
                # 时停加成
                time_slow_t = 90
                float_texts.append(FloatText(WIDTH//2, HEIGHT//2-40, "黑洞！", PURPLE, big=True))

            # 冷却递减
            if cd_fist > 0: cd_fist -= 1
            if cd_shield > 0: cd_shield -= 1
            if cd_missile > 0: cd_missile -= 1
            if cd_blackhole > 0: cd_blackhole -= 1
            if cd_double_fire > 0: cd_double_fire -= 1

            # 拖尾
            if L["detected"]:
                for _ in range(2):
                    particles.append(CometTrail(ship.x, ship.y,
                        (prev_lx-ship.x)*.1, (prev_ly-ship.y)*.1))

            # === 子弹更新 ===
            for b in bullets[:]:
                b.vx *= time_factor if time_factor < 1 else 1
                b.vy *= time_factor if time_factor < 1 else 1
                if not b.update():
                    bullets.remove(b); continue
                hit = False
                for met in meteorites[:]:
                    if b.collides(met.x, met.y, met.size):
                        if met.take_damage(b.damage):
                            for _ in range(15): particles.append(Explosion(met.x, met.y))
                            score += 10
                            float_texts.append(FloatText(met.x, met.y-20, "+10", GREEN))
                            meteorites.remove(met)
                        else:
                            for _ in range(3): particles.append(Spark(b.x, b.y, (200,230,255)))
                        hit = True; break
                if not hit and boss and b.collides(boss.x, boss.y, boss.size):
                    boss.take_damage(b.damage)
                    for _ in range(2): particles.append(Spark(b.x, b.y, (255,150,255)))
                    hit = True
                if hit: bullets.remove(b)

            # === 导弹更新 ===
            for ms in missiles[:]:
                if not ms.update():
                    missiles.remove(ms); continue
                # 火焰尾粒子
                if ms.trail_timer % 2 == 0:
                    particles.append(Particle(ms.x, ms.y, random.uniform(-1,1), random.uniform(-1,1),
                        3, 18, (255,150,80)))
                hit = False
                for met in meteorites[:]:
                    if ms.collides(met.x, met.y, met.size):
                        for _ in range(25): particles.append(Explosion(ms.x, ms.y))
                        shockwaves.append(Shockwave(ms.x, ms.y, max_r=140, color=(255,180,80), speed=10))
                        if met.take_damage(ms.damage):
                            score += 10
                            meteorites.remove(met)
                        hit = True; break
                if not hit and boss and ms.collides(boss.x, boss.y, boss.size):
                    boss.take_damage(ms.damage)
                    for _ in range(20): particles.append(Explosion(ms.x, ms.y))
                    shockwaves.append(Shockwave(ms.x, ms.y, max_r=160, color=(255,180,80), speed=10))
                    hit = True
                if hit: missiles.remove(ms)

            # === 激光伤害 ===
            if laser:
                for met in meteorites[:]:
                    if laser.hit_test(met.x, met.y, met.size):
                        if met.take_damage(laser.damage):
                            for _ in range(15): particles.append(Explosion(met.x, met.y))
                            score += 10
                            meteorites.remove(met)
                        if frame_count % 3 == 0:
                            particles.append(Spark(met.x, met.y, (255,150,255)))
                if boss and laser.hit_test(boss.x, boss.y, boss.size):
                    boss.take_damage(laser.damage)
                    if frame_count % 4 == 0:
                        particles.append(Spark(boss.x + random.uniform(-30,30),
                                               boss.y + random.uniform(-30,30), (255,150,255)))

            # === 黑洞影响 ===
            for bh in black_holes[:]:
                if not bh.update():
                    black_holes.remove(bh); continue
                # 拉拽 + 伤害
                for met in meteorites[:]:
                    if bh.affects(met.x, met.y):
                        bh.pull(met, strength=4)
                        if frame_count % 5 == 0:
                            if met.take_damage(2):
                                score += 10
                                for _ in range(10): particles.append(Explosion(met.x, met.y))
                                meteorites.remove(met)
                for bb in boss_bullets[:]:
                    if bh.affects(bb.x, bb.y):
                        bh.pull(bb, strength=2)
                        if math.hypot(bb.x-bh.x, bb.y-bh.y) < 30:
                            boss_bullets.remove(bb)
                if boss and bh.affects(boss.x, boss.y):
                    if frame_count % 6 == 0:
                        boss.take_damage(3)

            # === 重力波 / 冲击波 ===
            waves = [w for w in waves if w.update()]
            shockwaves = [s for s in shockwaves if s.update()]

            # === Boss 子弹 ===
            for bb in boss_bullets[:]:
                bb.vx *= time_factor; bb.vy *= time_factor
                if not bb.update():
                    boss_bullets.remove(bb); continue
                if bb.collides(ship.x, ship.y, 20):
                    if ship.shield_active:
                        for _ in range(15): particles.append(Spark(bb.x, bb.y, (180,230,255)))
                        boss_bullets.remove(bb)
                    elif ship.invincible <= 0:
                        if ship.take_damage(12):
                            game_over = True
                            for _ in range(120): particles.append(Explosion(ship.x, ship.y))
                        float_texts.append(FloatText(ship.x, ship.y-30, "-12", RED))
                        for _ in range(15): particles.append(Explosion(bb.x, bb.y))
                        boss_bullets.remove(bb)

            # === 能量星 ===
            for star in energy_stars[:]:
                star.update((ship.x, ship.y) if (L["detected"] and L["fist"]) else None)
                if star.collides(ship.x, ship.y, 30):
                    combo += 1; combo_timer = 120
                    pts = 10*combo; score += pts
                    ship.heal(6); ship.energy = min(ship.max_energy, ship.energy+15)
                    float_texts.append(FloatText(star.x, star.y-20, f"+{pts}"))
                    for _ in range(20): particles.append(Explosion(star.x, star.y))
                    energy_stars.remove(star); energy_stars.append(EnergyStar())
                    if score >= level*250:
                        level += 1
                        float_texts.append(FloatText(WIDTH//2, HEIGHT//2-60, f"第 {level} 关！", GREEN, big=True))
                        for _ in range(60): particles.append(Explosion(WIDTH//2, HEIGHT//2))
                        shockwaves.append(Shockwave(WIDTH//2, HEIGHT//2, max_r=500, color=GREEN, speed=14))
                        if level % 3 == 0 and level not in boss_levels_done and boss is None:
                            boss = Boss(level)
                            float_texts.append(FloatText(WIDTH//2, HEIGHT//2+20, "警告：BOSS 来袭！", RED, big=True))

            # === 陨石 ===
            for met in meteorites[:]:
                # 时停减速
                ovx, ovy = met.vx, met.vy
                met.vx *= time_factor; met.vy *= time_factor
                if not met.update():
                    meteorites.remove(met); continue
                met.vx, met.vy = ovx, ovy
                if met.collides(ship.x, ship.y, 18):
                    if ship.shield_active:
                        for _ in range(30): particles.append(Explosion(met.x, met.y))
                        float_texts.append(FloatText(met.x, met.y, "已格挡", CYAN))
                        meteorites.remove(met)
                    elif ship.invincible <= 0:
                        if ship.take_damage(18):
                            game_over = True
                            for _ in range(120): particles.append(Explosion(ship.x, ship.y))
                        combo = 0
                        float_texts.append(FloatText(ship.x, ship.y-30, "-18", RED))
                        for _ in range(40): particles.append(Explosion(met.x, met.y))
                        waves.append(GravityWave(met.x, met.y, color=(255,80,80), max_r=200, speed=10))
                        meteorites.remove(met)

            # === Boss 更新 ===
            if boss:
                actions = boss.update(ship.x, ship.y)
                for act in actions:
                    if act[0] == "bullet":
                        _, bx, by, ba, bs, bd, bc = act
                        bullet = Bullet(bx, by, ba, bs, bd, bc, size=6)
                        boss_bullets.append(bullet)
                    elif act[0] == "shockwave":
                        _, sx, sy = act
                        shockwaves.append(Shockwave(sx, sy, max_r=600, color=PURPLE, speed=14))
                    elif act[0] == "summon_meteor":
                        for _ in range(2):
                            meteorites.append(Meteorite(level, big=True))
                if boss.phase == "phase1" or boss.phase == "phase2" or boss.phase == "phase3":
                    if boss.collides_ship(ship.x, ship.y, 20):
                        if not ship.shield_active and ship.invincible <= 0:
                            if ship.take_damage(25): game_over = True
                if boss.phase == "dying":
                    for _ in range(8):
                        particles.append(Explosion(boss.x + random.uniform(-60,60),
                                                   boss.y + random.uniform(-60,60)))
                    boss.size -= 1.2
                    if boss.size < 8:
                        score += 300 * boss.level
                        float_texts.append(FloatText(boss.x, boss.y, f"BOSS 击破 +{300*boss.level}", GOLD, big=True))
                        boss_levels_done.add(boss.level)
                        ship.heal(60); ship.energy = ship.max_energy
                        shockwaves.append(Shockwave(boss.x, boss.y, max_r=900, color=GOLD, speed=20))
                        boss = None

            if combo_timer > 0: combo_timer -= 1
            else: combo = 0

            spawn_timer += 1
            spawn_thresh = 75 if boss else 130
            if spawn_timer > spawn_thresh:
                spawn_timer = 0
                if len(energy_stars) < 4+level: energy_stars.append(EnergyStar())
                max_met = 4 if boss else min(3+level, 10)
                if len(meteorites) < max_met:
                    meteorites.append(Meteorite(level, big=(level>3 and random.random()<0.15)))

        # 粒子
        particles = [p for p in particles if p.update()]
        if len(particles) > 1200: particles = particles[-1200:]
        float_texts = [f for f in float_texts if f.update()]
        background.update()
        prev_lx, prev_ly = ship.x, ship.y

        prev_left_fist = L["detected"] and L["fist"]
        prev_right_pinch = R["detected"] and R["pinch"]
        prev_both_fist = L["detected"] and R["detected"] and L["fist"] and R["fist"]

        # ========== 绘制 ==========
        background.draw(screen)

        # 时停滤镜
        if time_slow_t > 0:
            tint = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            tint.fill((100, 80, 200, 30))
            screen.blit(tint, (0,0))

        for sw in shockwaves: sw.draw(screen)
        for w in waves: w.draw(screen)
        for star in energy_stars: star.draw(screen)
        for met in meteorites: met.draw(screen)
        if boss: boss.draw(screen)
        for bh in black_holes: bh.draw(screen)
        for b in bullets: b.draw(screen)
        for bb in boss_bullets: bb.draw(screen)
        for ms in missiles: ms.draw(screen)
        if laser: laser.draw(screen)
        for p in particles: p.draw(screen)
        if not game_over: ship.draw(screen)
        for ft in float_texts: ft.draw(screen)

        # 左手：校准摇杆显示（屏幕左下角）
        if L["detected"] and L["pos"]:
            ljoy_cx, ljoy_cy = 130, HEIGHT - 270
            ljoy_r = 60
            pygame.draw.circle(screen, (10, 30, 50), (ljoy_cx, ljoy_cy), ljoy_r+4)
            pygame.draw.circle(screen, CYAN, (ljoy_cx, ljoy_cy), ljoy_r, 2)
            pygame.draw.circle(screen, (40, 80, 110), (ljoy_cx, ljoy_cy), 8, 1)
            for da in [0, math.pi/2, math.pi, -math.pi/2]:
                tx2 = ljoy_cx + math.cos(da)*(ljoy_r-6)
                ty2 = ljoy_cy + math.sin(da)*(ljoy_r-6)
                pygame.draw.circle(screen, (60, 140, 180), (int(tx2), int(ty2)), 2)

            if move_center is None:
                progress = min(1.0, move_calib_t / 30)
                pygame.draw.arc(screen, GREEN, (ljoy_cx-ljoy_r, ljoy_cy-ljoy_r, ljoy_r*2, ljoy_r*2),
                                -math.pi/2, -math.pi/2 + progress * 2*math.pi, 4)
                ct = render_text("校准中", font_tiny, GREEN, glow=GREEN)
                screen.blit(ct, (ljoy_cx-ct.get_width()//2, ljoy_cy-7))
            else:
                ox = (L["pos"][0] - move_center[0]) * move_sensitivity
                oy = (L["pos"][1] - move_center[1]) * move_sensitivity
                mag = math.hypot(ox, oy)
                if mag > 1.0: ox /= mag; oy /= mag
                lstick_x = ljoy_cx + ox * ljoy_r
                lstick_y = ljoy_cy + oy * ljoy_r
                pygame.draw.line(screen, CYAN, (ljoy_cx, ljoy_cy),
                                 (int(lstick_x), int(lstick_y)), 3)
                pygame.draw.circle(screen, CYAN, (int(lstick_x), int(lstick_y)), 14)
                pygame.draw.circle(screen, (200,240,255), (int(lstick_x), int(lstick_y)), 8)

            jl = render_text("移动", font_tiny, CYAN)
            screen.blit(jl, (ljoy_cx-jl.get_width()//2, ljoy_cy-ljoy_r-18))
            gtxt = "握拳" if L["fist"] else ("张开" if L["open"] else "")
            if gtxt:
                gt = render_text(gtxt, font_tiny, WHITE, glow=CYAN)
                screen.blit(gt, (ljoy_cx-gt.get_width()//2, ljoy_cy+ljoy_r+4))

        # 右手：校准摇杆显示
        if R["detected"] and R["pos"]:
            joy_cx, joy_cy = WIDTH - 130, HEIGHT - 270
            joy_r = 60
            # 摇杆底盘
            pygame.draw.circle(screen, (40, 20, 60), (joy_cx, joy_cy), joy_r+4)
            pygame.draw.circle(screen, MAGENTA, (joy_cx, joy_cy), joy_r, 2)
            pygame.draw.circle(screen, (80, 40, 100), (joy_cx, joy_cy), 8, 1)
            for da in [0, math.pi/2, math.pi, -math.pi/2]:
                tx = joy_cx + math.cos(da)*(joy_r-6)
                ty = joy_cy + math.sin(da)*(joy_r-6)
                pygame.draw.circle(screen, (120,80,140), (int(tx), int(ty)), 2)

            if aim_center is None:
                # 校准中
                progress = min(1.0, aim_calib_t / 30)
                pygame.draw.arc(screen, GREEN, (joy_cx-joy_r, joy_cy-joy_r, joy_r*2, joy_r*2),
                                -math.pi/2, -math.pi/2 + progress * 2*math.pi, 4)
                ct = render_text("校准中", font_tiny, GREEN, glow=GREEN)
                screen.blit(ct, (joy_cx-ct.get_width()//2, joy_cy-7))
            else:
                # 摇杆指示
                ox = (R["pos"][0] - aim_center[0]) * aim_sensitivity
                oy = (R["pos"][1] - aim_center[1]) * aim_sensitivity
                mag = math.hypot(ox, oy)
                if mag > 1.0: ox /= mag; oy /= mag
                stick_x = joy_cx + ox * joy_r
                stick_y = joy_cy + oy * joy_r
                pygame.draw.line(screen, MAGENTA, (joy_cx, joy_cy),
                                 (int(stick_x), int(stick_y)), 3)
                pygame.draw.circle(screen, MAGENTA, (int(stick_x), int(stick_y)), 14)
                pygame.draw.circle(screen, (255,200,240), (int(stick_x), int(stick_y)), 8)

            jl = render_text("瞄准  (按 C 重新校准双手)", font_tiny, MAGENTA)
            screen.blit(jl, (joy_cx-jl.get_width()//2, joy_cy-joy_r-18))
            gtxt = ""
            if R["point"]: gtxt = "食指"
            elif R["pinch"]: gtxt = "捏合"
            elif R["open"]: gtxt = "张开"
            if gtxt:
                gt = render_text(gtxt, font_tiny, WHITE, glow=MAGENTA)
                screen.blit(gt, (joy_cx-gt.get_width()//2, joy_cy+joy_r+4))

            # 飞船前方瞄准线
            line_len = 220
            ex = ship.x + math.cos(ship.angle) * line_len
            ey = ship.y + math.sin(ship.angle) * line_len
            pygame.draw.line(screen, (255,100,220), (int(ship.x), int(ship.y)), (int(ex), int(ey)), 2)
            for da in [2.6, -2.6]:
                pa = ship.angle + math.pi + da
                px = ex + math.cos(pa)*10
                py = ey + math.sin(pa)*10
                pygame.draw.line(screen, MAGENTA, (int(ex), int(ey)), (int(px), int(py)), 2)

        # === HUD ===
        # 顶部条
        hud_top = pygame.Surface((WIDTH, 60), pygame.SRCALPHA)
        draw_gradient_rect(hud_top, (0,0,WIDTH,60), (0,0,30,180), (10,5,40,80))
        hud_top.set_alpha(200)
        screen.blit(hud_top, (0,0))
        pygame.draw.line(screen, CYAN, (0,60), (WIDTH,60), 1)

        score_t = render_text(f"分数  {score:,}", font_med, GOLD, glow=ORANGE)
        screen.blit(score_t, (24, 14))

        if combo > 1:
            combo_t = render_text(f"连击 ×{combo}", font_med, CYAN, glow=MAGENTA)
            screen.blit(combo_t, (300, 14))

        lv_t = render_text(f"第 {level} 关", font_med, GREEN, glow=CYAN)
        screen.blit(lv_t, (WIDTH//2 - lv_t.get_width()//2, 14))

        # HP 条
        hp_x, hp_y, hp_w, hp_h = WIDTH-360, 14, 240, 22
        pygame.draw.rect(screen, (60,0,0), (hp_x-3, hp_y-3, hp_w+6, hp_h+6))
        pygame.draw.rect(screen, (30,15,25), (hp_x, hp_y, hp_w, hp_h))
        ratio = max(0, ship.hp/ship.max_hp)
        if ratio > 0.5: hp_c1, hp_c2 = (40,150,60), (120,250,140)
        elif ratio > 0.25: hp_c1, hp_c2 = (180,140,40), (255,220,80)
        else: hp_c1, hp_c2 = (180,30,40), (255,80,90)
        draw_gradient_rect(screen, (hp_x, hp_y, max(0,int(hp_w*ratio)), hp_h), hp_c1, hp_c2, vertical=True)
        pygame.draw.rect(screen, WHITE, (hp_x, hp_y, hp_w, hp_h), 1)
        hp_label = render_text(f"生命 {max(0,int(ship.hp))}/{ship.max_hp}", font_small, WHITE)
        screen.blit(hp_label, (hp_x+hp_w//2-hp_label.get_width()//2, hp_y+3))

        # 能量条（HP 下方）
        en_x = hp_x; en_y = hp_y + 26; en_w = hp_w; en_h = 10
        pygame.draw.rect(screen, (10,10,40), (en_x, en_y, en_w, en_h))
        er = ship.energy / ship.max_energy
        draw_gradient_rect(screen, (en_x, en_y, int(en_w*er), en_h), (40,80,200), (140,180,255), vertical=True)
        pygame.draw.rect(screen, (140,180,255), (en_x, en_y, en_w, en_h), 1)
        en_label = render_text(f"能量 {int(ship.energy)}", font_tiny, (200,220,255))
        screen.blit(en_label, (en_x+4, en_y-1))

        # Boss 血条
        if boss and boss.entered: boss.draw_hp_bar(screen)

        # 技能图标（底部）
        skill_y = HEIGHT - 70
        skills = [
            ("左拳",   "重力波",   CYAN,    cd_fist,      24, ship.energy >= 10),
            ("左张",   "护盾",     GREEN,   cd_shield,    240, ship.energy >= 20),
            ("右指",   "激光",     PURPLE,  0,            1,   ship.energy >= 1),
            ("右捏",   "导弹",     ORANGE,  cd_missile,   90,  ship.energy >= 15),
            ("双拳",   "黑洞",     MAGENTA, cd_blackhole, 360, ship.energy >= 60),
        ]
        sw = 175; sx0 = WIDTH//2 - sw*5//2 + 30
        for i, (key, name, col, cd, max_cd, can) in enumerate(skills):
            x = sx0 + i*sw
            ready = (cd <= 0) and can
            box_col = col if ready else (60, 60, 80)
            # 背景
            box = pygame.Surface((sw-10, 50), pygame.SRCALPHA)
            box.fill((10,10,30,180))
            screen.blit(box, (x, skill_y))
            pygame.draw.rect(screen, box_col, (x, skill_y, sw-10, 50), 2)
            # 文字
            kt = render_text(key, font_tiny, col if ready else (140,140,170))
            screen.blit(kt, (x+8, skill_y+5))
            nt = render_text(name, font_small, WHITE if ready else (160,160,180))
            screen.blit(nt, (x+8, skill_y+22))
            # 冷却
            if cd > 0:
                cd_w = int((sw-10) * (1 - cd/max_cd))
                ovl = pygame.Surface((sw-10-cd_w, 50), pygame.SRCALPHA)
                ovl.fill((0,0,0,180))
                screen.blit(ovl, (x+cd_w, skill_y))
                cdt = render_text(f"{cd//60+1}秒", font_small, RED)
                screen.blit(cdt, (x+sw-44, skill_y+18))
            elif not can:
                # 能量不足
                ovl = pygame.Surface((sw-10, 50), pygame.SRCALPHA)
                ovl.fill((0,0,0,140))
                screen.blit(ovl, (x, skill_y))
                lk = render_text("能量不足", font_tiny, (160,140,80))
                screen.blit(lk, (x+sw-58, skill_y+22))

        # 时停指示
        if time_slow_t > 0:
            ts = render_text(f"时停 {time_slow_t//60+1}秒", font_med, PURPLE, glow=MAGENTA)
            screen.blit(ts, (WIDTH//2-ts.get_width()//2, HEIGHT-110))

        # 摄像头预览 - 右下角
        cam = state["frame"]
        if cam is not None:
            cs = pygame.surfarray.make_surface(np.transpose(cam, (1,0,2)))
            cs.set_alpha(200)
            screen.blit(cs, (WIDTH-210, HEIGHT-180))
            pygame.draw.rect(screen, (140,180,255), (WIDTH-210, HEIGHT-180, 200, 150), 1)
            # 双手在预览中
            for h, col in [(L, CYAN), (R, MAGENTA)]:
                if h["detected"] and h["pos"]:
                    px = WIDTH-210 + int(h["pos"][0]*200)
                    py = HEIGHT-180 + int(h["pos"][1]*150)
                    pygame.draw.circle(screen, col, (px, py), 6, 2)

        # 双手追踪状态
        l_st = "左:在" if L["detected"] else "左:无"
        r_st = "右:在" if R["detected"] else "右:无"
        l_c = GREEN if L["detected"] else RED
        r_c = GREEN if R["detected"] else RED
        screen.blit(render_text(l_st, font_small, l_c), (WIDTH-280, HEIGHT-200))
        screen.blit(render_text(r_st, font_small, r_c), (WIDTH-240, HEIGHT-200))

        # FPS
        fps_t = render_text(f"帧率:{int(clock.get_fps())}  粒子:{len(particles)}", font_tiny, (100,120,160))
        screen.blit(fps_t, (10, HEIGHT-22))

        if game_over:
            ov = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA); ov.fill((0,0,10,180)); screen.blit(ov, (0,0))
            t = render_text("游戏结束", font_huge, RED, glow=ORANGE)
            screen.blit(t, (WIDTH//2-t.get_width()//2, HEIGHT//2-100))
            s = render_text(f"最终分数  {score:,}", font_large, GOLD, glow=ORANGE)
            screen.blit(s, (WIDTH//2-s.get_width()//2, HEIGHT//2+10))
            l = render_text(f"已到第 {level} 关", font_med, CYAN)
            screen.blit(l, (WIDTH//2-l.get_width()//2, HEIGHT//2+70))
            r = render_text("按 R 重新开始  /  ESC 退出", font_med, WHITE)
            screen.blit(r, (WIDTH//2-r.get_width()//2, HEIGHT//2+130))

        pygame.display.flip()

    tracker.stop(); pygame.quit(); sys.exit()


if __name__ == "__main__":
    main()
