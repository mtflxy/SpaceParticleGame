"""
一键启动太空粒子手控游戏
双击运行即可，自动安装所有依赖
"""
import subprocess
import sys
import os

def install_if_missing(package, import_name=None):
    """检测并安装缺失的包"""
    name = import_name or package
    try:
        __import__(name)
        return True
    except ImportError:
        print(f"  正在安装 {package} ...")
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", package, "-q"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        return True

def main():
    print("=" * 50)
    print("  太空粒子手控游戏 - 环境检测")
    print("=" * 50)
    print()

    deps = [
        ("pygame", "pygame"),
        ("opencv-python", "cv2"),
        ("mediapipe", "mediapipe"),
        ("numpy", "numpy"),
    ]

    all_ok = True
    for pkg, imp in deps:
        try:
            __import__(imp)
            print(f"  [OK] {pkg}")
        except ImportError:
            print(f"  [--] {pkg} 未安装，正在安装...")
            try:
                subprocess.check_call(
                    [sys.executable, "-m", "pip", "install", pkg],
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE
                )
                print(f"  [OK] {pkg} 安装成功")
            except subprocess.CalledProcessError:
                print(f"  [!!] {pkg} 安装失败，请手动运行: pip install {pkg}")
                all_ok = False

    if not all_ok:
        print("\n部分依赖安装失败，请检查网络后重试。")
        input("按回车退出...")
        return

    print()
    print("  所有依赖就绪，启动游戏...")
    print("=" * 50)
    print()

    # 启动游戏
    game_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "space_hand_game.py")
    os.execv(sys.executable, [sys.executable, game_path])


if __name__ == "__main__":
    main()
