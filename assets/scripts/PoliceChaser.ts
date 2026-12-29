import { _decorator, CCFloat, Component, find, Label, Node, tween, Tween, Vec3 } from 'cc';
import { Enemy } from './Enemy';
import { BribeOverlay } from './BribeOverlay';
import { ByeOverlay } from './ByeOverlay';
import { GameManager } from './GameManager';
import { GameTime } from './GameTime';
import { Player } from './Player';
import { SellBonusOverlay } from './SellBonusOverlay';

const { ccclass, property } = _decorator;

enum WatermelonPenaltyPhase {
    None,
    Repelling,
    Resetting,
}

enum BribeHoldPhase {
    None,
    Retreating,
    WaitingForTheft,
}

@ccclass('PoliceChaser')
export class PoliceChaser extends Component {
    @property({
        type: Node,
        displayName: 'Player',
        tooltip: 'Если не назначено, будет найден Canvas/Player',
    })
    playerNode: Node | null = null;

    @property({
        type: CCFloat,
        displayName: 'Speed Advantage',
        tooltip: 'Скорость бега копа на дороге = нормальная скорость игрока × это значение. К миру применяется разница с текущим скроллом игрока, поэтому при полной скорости нагоняет лишь на (advantage − 1).',
    })
    speedAdvantage = 1.1;

    @property({
        type: CCFloat,
        displayName: 'Min Distance To Player',
        tooltip: 'Минимальная дистанция по X, ближе которой коп не подходит, чтобы не перегонять игрока.',
    })
    minDistanceToPlayer = 120;

    @property({
        type: CCFloat,
        displayName: 'Chase Reset Distance',
        tooltip: 'Стартовая дистанция до игрока: сюда возвращает арбуз и отсюда начинается catch-up. 0 = запомнить автоматически при старте.',
    })
    chaseResetDistance = 0;

    @property({
        type: CCFloat,
        displayName: 'Catch-Up Max Extra Advantage',
        tooltip: 'Доп. преимущество к Speed Advantage, когда игрок ушёл дальше стартовой дистанции. 0 = выкл. При полной раскладке коп бежит как normalSpeed × (Speed Advantage + это).',
        min: 0,
        group: { name: 'Catch-Up', id: 'catchUp' },
    })
    catchUpMaxExtraAdvantage = 0.4;

    @property({
        type: CCFloat,
        displayName: 'Catch-Up Ramp Distance',
        tooltip: 'За сколько юнитов сверх стартовой дистанции бонус вырастает до максимума. 0 = взять стартовую дистанцию (Chase Reset Distance).',
        min: 0,
        group: { name: 'Catch-Up', id: 'catchUp' },
    })
    catchUpRampDistance = 0;

    @property({
        type: CCFloat,
        displayName: 'Off Screen Margin',
        tooltip: 'Насколько левее игрока коп считается «за экраном» перед твином на стартовую дистанцию.',
    })
    offScreenMargin = 800;

    @property({
        type: CCFloat,
        displayName: 'Reset Tween Duration',
        tooltip: 'Сколько секунд коп возвращается на стартовую дистанцию после ухода за экран.',
    })
    resetTweenDuration = 0.4;

    @property({
        type: CCFloat,
        displayName: 'Max Repel Duration',
        tooltip: 'Страховка: если коп не ушёл за экран за это время, всё равно запустить возврат.',
    })
    maxRepelDuration = 4;

    @property({
        type: CCFloat,
        displayName: 'Watermelon Slow Multiplier',
        tooltip: 'Во сколько раз снижается скорость, пока коп отбрасывается за экран.',
    })
    watermelonSlowMultiplier = 0.45;

    @property({
        type: CCFloat,
        displayName: 'Watermelon Invulnerability',
        tooltip: 'Пауза после полного цикла арбуза, перед повторным срабатыванием.',
    })
    watermelonInvulnerabilityDuration = 0.35;

    @property({
        type: CCFloat,
        displayName: 'Bribe Retreat Duration',
        tooltip: 'Сколько секунд мент «пересчитывает купюры» и отходит на стартовую дистанцию после взятки.',
        group: { name: 'Bribe', id: 'bribe' },
        min: 0.05,
    })
    bribeRetreatDuration = 0.8;

    @property({
        type: Label,
        displayName: 'Bribe Threat Label',
        tooltip: 'Показывать сумму следующей взятки, когда мент ближе половины стартовой дистанции.',
        group: { name: 'Bribe', id: 'bribe' },
    })
    bribeThreatLabel: Label | null = null;

    @property({
        type: CCFloat,
        displayName: 'Threat Show Fraction',
        tooltip: 'Показать HUD, когда дистанция ≤ Chase Reset Distance × это (0.5 = на половине пути).',
        group: { name: 'Bribe', id: 'bribe' },
        min: 0.05,
        max: 1,
    })
    bribeThreatShowFraction = 0.5;

    private player: Player | null = null;
    private movementSpeedMultiplier = 1;
    private penaltyPhase = WatermelonPenaltyPhase.None;
    private bribeHoldPhase = BribeHoldPhase.None;
    private repelVersion = 0;
    private invulnerabilityVersion = 0;
    private isWatermelonInvulnerable = false;
    private resetTween: Tween<Node> | null = null;
    private hasCapturedChaseResetDistance = false;

    public static applyWatermelonPenaltyTo(contactNode: Node | null) {
        let current: Node | null = contactNode;
        while (current) {
            const chaser = current.getComponent(PoliceChaser);
            if (chaser) {
                chaser.triggerWatermelonPenalty();
                return;
            }

            if (current.name === 'PoliceEnemy') {
                current.getComponent(Enemy)?.triggerWatermelonPenalty();
                return;
            }

            current = current.parent;
        }
    }

    public static notifyBribePaid() {
        for (const chaser of PoliceChaser.findAll()) {
            chaser.beginPostBribeRetreat();
        }
    }

    public static notifyTheftCommitted() {
        for (const chaser of PoliceChaser.findAll()) {
            chaser.onPlayerStoleItem();
        }
    }

    private static findAll(): PoliceChaser[] {
        const roots = [find('Canvas'), find('Canvas/LevelContainer'), find('LevelContainer')].filter(Boolean) as Node[];
        const result: PoliceChaser[] = [];
        const visit = (node: Node) => {
            const chaser = node.getComponent(PoliceChaser);
            if (chaser?.isValid) {
                result.push(chaser);
            }
            for (const child of node.children) {
                visit(child);
            }
        };
        for (const root of roots) {
            visit(root);
        }
        return result;
    }

    start() {
        this.scheduleOnce(() => {
            this.ensureChaseResetDistance();
            this.refreshBribeThreatHud(null);
        }, 0);
    }

    onDestroy() {
        this.stopResetTween();
    }

    update(deltaTime: number) {
        if (!GameManager.gameStarted || GameManager.isGamePaused) {
            this.refreshBribeThreatHud(null);
            return;
        }

        if (SellBonusOverlay.isActive || ByeOverlay.isActive || BribeOverlay.isActive) {
            this.refreshBribeThreatHud(null);
            return;
        }

        const player = this.getPlayer();
        if (!player) {
            this.refreshBribeThreatHud(null);
            return;
        }

        this.refreshBribeThreatHud(player);

        if (this.bribeHoldPhase === BribeHoldPhase.WaitingForTheft) {
            return;
        }

        if (this.bribeHoldPhase === BribeHoldPhase.Retreating) {
            return;
        }

        if (this.penaltyPhase === WatermelonPenaltyPhase.Resetting) {
            return;
        }

        const normalSpeed = player.getNormalSpeedX();
        const effectiveAdvantage = this.speedAdvantage + this.getCatchUpExtraAdvantage(player);
        const copRunSpeed = normalSpeed * effectiveAdvantage * this.movementSpeedMultiplier;
        const netApproachSpeed = copRunSpeed - player.speedX;
        if (netApproachSpeed !== 0) {
            this.applyHorizontalDelta(player, netApproachSpeed * GameTime.delta(deltaTime));
        }

        if (this.penaltyPhase === WatermelonPenaltyPhase.Repelling && this.isOffScreen(player)) {
            this.beginResetTween(player);
        }
    }

    public isHoldingAfterBribe() {
        return this.bribeHoldPhase !== BribeHoldPhase.None;
    }

    private beginPostBribeRetreat() {
        const player = this.getPlayer();
        if (!player || !this.ensureChaseResetDistance()) {
            this.bribeHoldPhase = BribeHoldPhase.WaitingForTheft;
            return;
        }

        this.stopResetTween();
        this.penaltyPhase = WatermelonPenaltyPhase.None;
        this.movementSpeedMultiplier = 1;
        this.bribeHoldPhase = BribeHoldPhase.Retreating;
        // Placeholder: позже сюда анимация «пересчёта купюр».
        this.beginResetTween(player, Math.max(0.05, this.bribeRetreatDuration), () => {
            this.bribeHoldPhase = BribeHoldPhase.WaitingForTheft;
        });
    }

    private onPlayerStoleItem() {
        if (this.bribeHoldPhase !== BribeHoldPhase.WaitingForTheft) {
            return;
        }

        this.bribeHoldPhase = BribeHoldPhase.None;
        const player = this.getPlayer();
        if (player && this.ensureChaseResetDistance()) {
            // Снова появляется на стартовой дистанции и начинает догон.
            this.snapToResetDistance(player);
        }
    }

    private snapToResetDistance(player: Player) {
        const currentWorldPosition = this.node.getWorldPosition(new Vec3());
        this.node.setWorldPosition(new Vec3(
            player.node.getWorldPosition(new Vec3()).x - this.chaseResetDistance,
            currentWorldPosition.y,
            currentWorldPosition.z,
        ));
    }

    private getCatchUpExtraAdvantage(player: Player) {
        const maxExtra = Math.max(0, this.catchUpMaxExtraAdvantage);
        if (maxExtra <= 0) {
            return 0;
        }

        if (!this.ensureChaseResetDistance()) {
            return 0;
        }

        const startDistance = Math.max(0, this.chaseResetDistance);
        const distance = this.getChaseDistance(player);
        const excess = distance - startDistance;
        if (excess <= 0) {
            return 0;
        }

        const ramp = this.catchUpRampDistance > 0 ? this.catchUpRampDistance : startDistance;
        if (ramp <= 0) {
            return maxExtra;
        }

        return maxExtra * Math.min(1, excess / ramp);
    }

    public triggerWatermelonPenalty() {
        if (this.isWatermelonInvulnerable || this.penaltyPhase !== WatermelonPenaltyPhase.None) {
            return false;
        }

        if (this.bribeHoldPhase !== BribeHoldPhase.None) {
            return false;
        }

        const player = this.getPlayer();
        if (!player) {
            return false;
        }

        if (!this.ensureChaseResetDistance()) {
            return false;
        }

        this.isWatermelonInvulnerable = true;
        this.stopResetTween();
        this.movementSpeedMultiplier = Math.max(0, Math.min(1, this.watermelonSlowMultiplier));

        if (this.isOffScreen(player) || this.getChaseDistance(player) >= this.chaseResetDistance) {
            this.beginResetTween(player);
        } else {
            this.beginRepelling();
        }

        return true;
    }

    private beginRepelling() {
        this.penaltyPhase = WatermelonPenaltyPhase.Repelling;
        const version = ++this.repelVersion;

        this.scheduleOnce(() => {
            if (this.penaltyPhase !== WatermelonPenaltyPhase.Repelling || this.repelVersion !== version) {
                return;
            }

            const player = this.getPlayer();
            if (!player) {
                this.finishWatermelonPenalty();
                return;
            }

            this.beginResetTween(player);
        }, Math.max(0, this.maxRepelDuration));
    }

    private beginResetTween(player: Player, duration = this.resetTweenDuration, onComplete?: () => void) {
        this.repelVersion++;
        this.penaltyPhase = WatermelonPenaltyPhase.Resetting;
        this.movementSpeedMultiplier = 1;
        this.stopResetTween();

        const currentWorldPosition = this.node.getWorldPosition(new Vec3());
        const targetWorldPosition = new Vec3(
            player.node.getWorldPosition(new Vec3()).x - this.chaseResetDistance,
            currentWorldPosition.y,
            currentWorldPosition.z,
        );

        this.resetTween = tween(this.node)
            .to(Math.max(0.05, duration), { worldPosition: targetWorldPosition }, { easing: 'quadOut' })
            .call(() => {
                this.resetTween = null;
                this.finishWatermelonPenalty();
                onComplete?.();
            })
            .start();
    }

    private finishWatermelonPenalty() {
        this.penaltyPhase = WatermelonPenaltyPhase.None;
        this.movementSpeedMultiplier = 1;
        this.stopResetTween();

        const invulnerabilityVersion = ++this.invulnerabilityVersion;
        this.scheduleOnce(() => {
            if (this.invulnerabilityVersion !== invulnerabilityVersion) {
                return;
            }

            this.isWatermelonInvulnerable = false;
        }, Math.max(0, this.watermelonInvulnerabilityDuration));
    }

    private ensureChaseResetDistance() {
        if (this.hasCapturedChaseResetDistance && this.chaseResetDistance > 0) {
            return true;
        }

        if (this.chaseResetDistance > 0) {
            this.hasCapturedChaseResetDistance = true;
            return true;
        }

        const player = this.getPlayer();
        if (!player) {
            return false;
        }

        const distance = this.getChaseDistance(player);
        if (distance <= 0) {
            return false;
        }

        this.chaseResetDistance = distance;
        this.hasCapturedChaseResetDistance = true;
        return true;
    }

    public getChaseDistance(player: Player) {
        return player.node.getWorldPosition(new Vec3()).x - this.node.getWorldPosition(new Vec3()).x;
    }

    public getChaseResetDistance() {
        return Math.max(0, this.chaseResetDistance);
    }

    private refreshBribeThreatHud(player: Player | null) {
        const label = this.bribeThreatLabel;
        if (!label?.isValid) {
            return;
        }

        const manager = GameManager.getInstance();
        if (!player || !manager || !this.ensureChaseResetDistance()) {
            label.node.active = false;
            return;
        }

        const startDistance = Math.max(1, this.chaseResetDistance);
        const threshold = startDistance * Math.max(0.05, Math.min(1, this.bribeThreatShowFraction));
        const distance = this.getChaseDistance(player);
        const show = distance > 0 && distance <= threshold
            && this.bribeHoldPhase === BribeHoldPhase.None
            && !BribeOverlay.isActive;

        label.node.active = show;
        if (show) {
            label.string = `Взятка: ${manager.getNextBribePrice()}₽`;
        }
    }

    private isOffScreen(player: Player) {
        return this.node.getWorldPosition(new Vec3()).x < player.node.getWorldPosition(new Vec3()).x - Math.max(0, this.offScreenMargin);
    }

    private getPlayer() {
        if (this.player && this.player.isValid) {
            return this.player;
        }

        const node = this.playerNode && this.playerNode.isValid
            ? this.playerNode
            : find('Canvas/Player');

        this.player = node?.getComponent(Player) ?? null;
        return this.player;
    }

    private applyHorizontalDelta(player: Player, deltaX: number) {
        if (Math.abs(deltaX) < 1e-6) return;

        const currentWorldPosition = this.node.getWorldPosition(new Vec3());
        const playerWorldPosition = player.node.getWorldPosition(new Vec3());
        const maxAllowedX = playerWorldPosition.x - Math.max(0, this.minDistanceToPlayer);
        let nextX = currentWorldPosition.x + deltaX;

        if (deltaX > 0) {
            nextX = Math.min(nextX, maxAllowedX);
            if (nextX <= currentWorldPosition.x) return;
        }

        this.node.setWorldPosition(new Vec3(nextX, currentWorldPosition.y, currentWorldPosition.z));
    }

    private stopResetTween() {
        if (this.resetTween) {
            this.resetTween.stop();
            this.resetTween = null;
        }
    }
}
