"""
Automated Prologue playthrough & crash/balloon detector via BizHawk HTTP bridge.
Starts from slot1.State ("Select play."), selects New File -> Furigana OFF -> OK,
then advances dialogue while saving keyframe screenshots on major screen changes
and detecting crashes/black screens/hangs.
"""
import pathlib, subprocess, sys, time
from PIL import Image

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from auto_bizhawk_test import BridgeServer, EMUHAWK, LUA_SCRIPT, SHOT_FILE, BRIDGE_PORT, analyze_shot

BASE = pathlib.Path(__file__).resolve().parent.parent
OUT_DIR = BASE / "output" / "playtest"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def run(rom_path: pathlib.Path, max_steps=180, boot=True):
    srv = BridgeServer()
    proc = subprocess.Popen(
        [
            EMUHAWK,
            f"--url_get=http://127.0.0.1:{BRIDGE_PORT}/cmd",
            f"--url_post=http://127.0.0.1:{BRIDGE_PORT}/result",
            f"--lua={LUA_SCRIPT}",
            str(rom_path),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        if not srv.wait_connected(timeout=30):
            print("[ERROR] BizHawk did not connect")
            return 2

        if boot:
            # Boot cleanly from frame 0 and navigate title -> Select play -> Show furigana?
            srv.send("advance", frames=450)
            for _ in range(40):
                srv.send("screenshot")
                info = analyze_shot(SHOT_FILE)
                if info["bot_h"] in ("de2646bd", "df488143"):  # "Select play." (JP or EN)
                    srv.send("touch", x=232, y=180, frames=5)
                    srv.send("advance", frames=45)
                elif info["bot_h"] in ("a8c65267", "9e3bc9cf"):  # "Show furigana?" (JP or EN)
                    srv.send("press", buttons="Down", frames=4)
                    srv.send("advance", frames=20)
                    srv.send("press", buttons="A", frames=4)
                    srv.send("advance", frames=90)
                    break
                else:
                    srv.send("press", buttons="A", frames=4)
                    srv.send("advance", frames=45)
        else:
            srv.send("loadstate", slot=1)
            srv.send("advance", frames=15)
            srv.send("press", buttons="A", frames=4)
            srv.send("advance", frames=45)
            srv.send("press", buttons="Down", frames=4)
            srv.send("advance", frames=20)
            srv.send("press", buttons="A", frames=4)
            srv.send("advance", frames=90)

        # Take post-menu screenshot
        srv.send("screenshot")
        Image.open(SHOT_FILE).save(OUT_DIR / "00_after_menu.png")
        info = analyze_shot(SHOT_FILE)
        print(f"AFTER MENU: top(nb={info['top_nb']},h={info['top_h']}) bot(nb={info['bot_nb']},h={info['bot_h']})")

        prev_hash = None
        same_streak = 0
        black_streak = 0
        shots_saved = 0

        for step in range(max_steps):
            srv.send("screenshot")
            info = analyze_shot(SHOT_FILE)
            st = srv.send("status")
            cur_hash = (info["top_h"], info["bot_h"])
            is_black = info["top_nb"] < 0.02 and info["bot_nb"] < 0.02

            if is_black:
                black_streak += 1
            else:
                black_streak = 0

            if cur_hash == prev_hash:
                same_streak += 1
            else:
                same_streak = 0
                # Save a few sample dialogue shots spaced out
                if shots_saved < 6 and step in (5, 15, 30, 50, 80, 120):
                    Image.open(SHOT_FILE).save(OUT_DIR / f"step_{step:03d}.png")
                    shots_saved += 1
            prev_hash = cur_hash

            if step % 10 == 0 or is_black or same_streak == 6:
                print(
                    f"  step {step:03d} f={st.get('frame'):6d} "
                    f"top(nb={info['top_nb']:.2f},h={info['top_h']}) "
                    f"bot(nb={info['bot_nb']:.2f},h={info['bot_h']}) "
                    f"same={same_streak} blk={black_streak}"
                )

            if black_streak >= 8:
                Image.open(SHOT_FILE).save(OUT_DIR / f"CRASH_black_step_{step:03d}.png")
                print(f"[CRASH] Black screen streak at step {step}!")
                return 1

            # If stuck on a touch menu/choice for 6 steps, save shot and try tapping center + lower buttons
            if same_streak == 6:
                Image.open(SHOT_FILE).save(OUT_DIR / f"stuck_step_{step:03d}.png")
                srv.send("touch", x=128, y=96, frames=5)
                srv.send("advance", frames=30)
            elif same_streak == 10:
                srv.send("touch", x=232, y=180, frames=5)
                srv.send("advance", frames=30)
            elif same_streak >= 14:
                Image.open(SHOT_FILE).save(OUT_DIR / f"STOP_stuck_step_{step:03d}.png")
                print(f"[STUCK] Screen unchanged for {same_streak} steps at step {step}")
                return 0
            else:
                # Advance dialogue quickly: press A, wait 15 frames
                srv.send("press", buttons="A", frames=3)
                srv.send("advance", frames=15)

        srv.send("screenshot")
        Image.open(SHOT_FILE).save(OUT_DIR / "99_final.png")
        print(f"[DONE] Completed {max_steps} steps without black-screen crash.")
        return 0
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        srv.close()


if __name__ == "__main__":
    rom = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(
        r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\conan_en.nds"
    )
    steps = int(sys.argv[2]) if len(sys.argv) > 2 else 150
    raise SystemExit(run(rom, steps))
