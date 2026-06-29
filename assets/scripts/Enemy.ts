import { _decorator, Component, CCFloat, Vec3 } from 'cc';
import { GameManager } from './GameManager';
import { GameTime } from './GameTime';

const { ccclass, property } = _decorator;

@ccclass('Enemy')
export class Enemy extends Component {
    @property({
        type: CCFloat,
        displayName: 'Speed X',
        tooltip: 'Скорость движения врага справа налево внутри чанка',
    })
    speedX = 300;

    @property({
        type: CCFloat,
        displayName: 'Watermelon Slow Multiplier',
        tooltip: 'Замедление PoliceEnemy после контакта с арбузом',
    })
    watermelonSlowMultiplier = 0.45;

    @property({
        type: CCFloat,
        displayName: 'Watermelon Slow Duration',
        tooltip: 'Сколько секунд длится замедление от арбуза',
    })
    watermelonSlowDuration = 1.1;

    @property({
        type: CCFloat,
        displayName: 'Watermelon Invulnerability',
        tooltip: 'Пауза перед повторным срабатыванием арбуза',
    })
    watermelonInvulnerabilityDuration = 0.35;

    private movementSpeedMultiplier = 1;
    private penaltyVersion = 0;
    private invulnerabilityVersion = 0;
    private isWatermelonInvulnerable = false;

    update(deltaTime: number) {
        if (!GameManager.gameStarted || GameManager.isGamePaused) return;

        const pos = this.node.position;
        this.node.setPosition(new Vec3(
            pos.x - this.speedX * this.movementSpeedMultiplier * GameTime.delta(deltaTime),
            pos.y,
            pos.z,
        ));
    }

    public triggerWatermelonPenalty() {
        if (this.node.name !== 'PoliceEnemy' || this.isWatermelonInvulnerable) {
            return false;
        }

        const restoreVersion = ++this.penaltyVersion;
        const invulnerabilityVersion = ++this.invulnerabilityVersion;
        const safeMultiplier = Math.max(0, Math.min(1, this.watermelonSlowMultiplier));

        this.movementSpeedMultiplier = safeMultiplier;
        this.isWatermelonInvulnerable = true;

        this.scheduleOnce(() => {
            if (this.penaltyVersion !== restoreVersion) {
                return;
            }

            this.movementSpeedMultiplier = 1;
        }, Math.max(0, this.watermelonSlowDuration));

        this.scheduleOnce(() => {
            if (this.invulnerabilityVersion !== invulnerabilityVersion) {
                return;
            }

            this.isWatermelonInvulnerable = false;
        }, Math.max(0, this.watermelonInvulnerabilityDuration));

        return true;
    }
}
