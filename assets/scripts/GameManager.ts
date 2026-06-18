import { _decorator, Component, Node, Vec3, find } from 'cc';
import { GameTime } from './GameTime';
import { Player } from './Player';
import { InventoryStore } from './InventoryStore';

const { ccclass } = _decorator;

export type PlayerRuntimeTuning = {
    speedX: number;
    jumpHeight: number;
    minJumpHeight: number;
    jumpHoldTime: number;
    Money: number;
};

@ccclass('GameManager')
export class GameManager extends Component {
    public static gameStarted: boolean = false;
    public static isGamePaused: boolean = true;
    public static playerRuntimeTuning: PlayerRuntimeTuning | null = null;

    private playerNode: Node | null = null;
    private levelChunkTargets: Node[] = [];
    private readonly levelChunkNamePrefix = 'LevelChunk_';
    private lastSyncedAnimationScale = 1;

    start() {
        this.refreshChunkTargets();
    }

    update(deltaTime: number) {
        this.syncAnimationTimeScale();
        if (!GameManager.gameStarted || GameManager.isGamePaused) return;

        this.refreshChunkTargets();

        const player = this.getPlayerComponent();
        if (!player) return;

        const scrollSpeed = player.speedX;
        if (scrollSpeed === 0) return;

        const offset = -scrollSpeed * GameTime.delta(deltaTime);
        for (const target of this.levelChunkTargets) {
            if (!target || !target.isValid) continue;
            if (target === this.node) continue;

            const pos = target.position;
            target.setPosition(new Vec3(pos.x + offset, pos.y, pos.z));
        }
    }

    private syncAnimationTimeScale() {
        const timeScale = GameTime.scale;
        if (timeScale === 1 && this.lastSyncedAnimationScale === 1) {
            return;
        }

        GameTime.syncAnimationsUnder(find('Canvas'));
        this.lastSyncedAnimationScale = timeScale;
    }

    private getPlayerComponent() {
        const playerNode = this.playerNode || find('Canvas/Player');
        this.playerNode = playerNode || null;
        return this.playerNode?.getComponent(Player) ?? null;
    }

    public static getPlayer() {
        return find('Canvas/Player')?.getComponent(Player) ?? null;
    }

    private refreshChunkTargets() {
        const canvas = find('Canvas');
        if (!canvas) return;

        const chunks: Node[] = [];
        const visit = (node: Node) => {
            if (node.name.startsWith(this.levelChunkNamePrefix)) {
                chunks.push(node);
                return;
            }

            for (const child of node.children) {
                visit(child);
            }
        };

        visit(canvas);
        this.levelChunkTargets = chunks;
    }

    public static resetGameState() {
        GameManager.gameStarted = false;
        GameManager.isGamePaused = true;
        GameTime.reset();
        InventoryStore.clear();
    }
}
