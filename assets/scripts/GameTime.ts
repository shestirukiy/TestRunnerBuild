import { Animation, Node } from 'cc';

export class GameTime {
    private static _scale = 1;

    public static get scale() {
        return GameTime._scale;
    }

    public static set scale(value: number) {
        GameTime._scale = Math.max(0, value);
    }

    public static delta(deltaTime: number) {
        return deltaTime * GameTime._scale;
    }

    public static reset() {
        GameTime._scale = 1;
    }

    public static applyToAnimation(animation: Animation | null) {
        if (!animation?.isValid) {
            return;
        }

        const timeScale = GameTime._scale;
        for (const clip of animation.clips) {
            const state = animation.getState(clip.name);
            if (state) {
                state.speed = timeScale;
            }
        }
    }

    public static syncAnimationsUnder(root: Node | null) {
        if (!root?.isValid) {
            return;
        }

        for (const animation of root.getComponentsInChildren(Animation)) {
            GameTime.applyToAnimation(animation);
        }
    }
}
