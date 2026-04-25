import { _decorator, Component, Node, Vec3, Prefab, instantiate, find, CCFloat } from 'cc';
const { ccclass, property } = _decorator;

@ccclass('LivesPanel')
export class LivesPanel extends Component {
    @property(Prefab)
    heartPrefab: Prefab | null = null;

    @property(Node)
    heartContainer: Node | null = null;

    @property({
        type: CCFloat,
        displayName: 'Heart Spacing',
        tooltip: 'Расстояние между сердечками по X'
    })
    heartSpacing = 48;

    @property({
        type: CCFloat,
        displayName: 'Heart Start X',
        tooltip: 'Стартовое смещение сердечек по X'
    })
    heartStartX = 0;

    @property({
        type: CCFloat,
        displayName: 'Heart Start Y',
        tooltip: 'Стартовое смещение сердечек по Y'
    })
    heartStartY = 0;

    private currentLives = 0;
    private spawnedHearts: Node[] = [];

    public initialize(lives: number) {
        this.currentLives = Math.max(0, Math.floor(lives));
        this.buildHearts();
    }

    public consumeLife(): boolean {
        if (this.currentLives <= 0) {
            return false;
        }

        this.currentLives--;
        const heart = this.spawnedHearts.pop();
        if (heart && heart.isValid) {
            heart.destroy();
        }

        return this.currentLives > 0;
    }

    public clearHearts() {
        for (const heart of this.spawnedHearts) {
            if (heart && heart.isValid) {
                heart.destroy();
            }
        }
        this.spawnedHearts.length = 0;
    }

    private resolveHeartContainer(): Node | null {
        return this.heartContainer
            || this.node.getChildByName('HeartsSprites')
            || find('Canvas/LivesPanel/HeartsSprites')
            || find('Canvas/HeartsSprites')
            || find('LivesPanel/HeartsSprites')
            || find('HeartsSprites');
    }

    private buildHearts() {
        const container = this.resolveHeartContainer();
        if (!container) return;

        for (const child of container.children.slice()) {
            child.destroy();
        }
        this.spawnedHearts.length = 0;

        if (!this.heartPrefab) return;

        for (let i = 0; i < this.currentLives; i++) {
            const heart = instantiate(this.heartPrefab);
            heart.setParent(container);
            heart.setPosition(new Vec3(this.heartStartX + i * this.heartSpacing, this.heartStartY, 0));
            this.spawnedHearts.push(heart);
        }
    }
}
