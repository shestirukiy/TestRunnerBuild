import { _decorator, Component, Node, Vec3, input, Input, EventMouse, EventTouch, Animation, AnimationClip, Collider2D, Contact2DType, IPhysics2DContact, CCFloat, CCInteger, director } from 'cc';
import { GameManager, JUMP_UPGRADE_MAX } from './GameManager';
import { GameTime } from './GameTime';
import { GameOverUI } from './GameOverUI';
import { ScoreManager } from './ScoreManager';
import { WinUI } from './WinUI';
import { TutorialController } from './TutorialController';
import { SellBonusOverlay } from './SellBonusOverlay';
import { BribeOverlay } from './BribeOverlay';
import { ByeOverlay } from './ByeOverlay';
import { PoliceChaser } from './PoliceChaser';
const { ccclass, property } = _decorator;

const ANIMATIONS_GROUP = { name: 'Анимации', id: 'playerAnimations', displayOrder: 2 };

@ccclass('Player')
export class Player extends Component {

    @property({
        type: CCFloat,
        displayName: 'Speed X',
        tooltip: 'Скорость горизонтального бега игрока по оси X',
    })
    speedX = 300;

    @property(Node)
    winPanel: Node | null = null;

    @property(ScoreManager)
    scoreManager: ScoreManager | null = null;

    @property(Node)
    gameOverPanel: Node | null = null;

    @property({
        type: Animation,
        group: ANIMATIONS_GROUP,
        displayName: 'Animation',
        tooltip: 'Компонент Animation на персонаже',
    })
    anim: Animation | null = null;

    @property({
        group: ANIMATIONS_GROUP,
        displayName: 'Idle',
        tooltip: 'Стоит на месте: старт, game over, win',
    })
    idleAnimationClip = 'GopIdleAnim';

    @property({
        group: ANIMATIONS_GROUP,
        displayName: 'Run',
        tooltip: 'Бег по земле',
    })
    runAnimationClip = 'GopRunAnim';

    @property({
        group: ANIMATIONS_GROUP,
        displayName: 'Jump',
        tooltip: 'Обычный и воздушный прыжок',
    })
    jumpAnimationClip = 'GopJumpAnim';

    @property({
        group: ANIMATIONS_GROUP,
        displayName: 'Damage',
        tooltip: 'Получение урона от ямы',
    })
    damageAnimationClip = 'GopDamageAnim';

    @property({
        group: ANIMATIONS_GROUP,
        displayName: 'Purchase',
        tooltip: 'После покупки у продавца. Оставьте пустым — анимация пропускается, игрок сразу бежит дальше',
    })
    purchaseAnimationClip = '';

    @property({
        type: CCFloat,
        displayName: 'Min Jump Height',
        tooltip: 'Высота короткого прыжка при быстром отпускании. Не зависит от апгрейда',
    })
    minJumpHeight = 70;

    @property({
        type: CCFloat,
        displayName: 'Jump Hold Time',
        tooltip: 'Сколько можно удерживать прыжок для набора высоты',
    })
    jumpHoldTime = 0.18;

    @property({
        type: CCFloat,
        displayName: 'Gravity',
        tooltip: 'Вертикальное ускорение при прыжке (мировые единицы/с²). Вместе с высотой прыжка задаёт дугу и время в воздухе',
    })
    gravity = 2000;

    @property({
        type: CCInteger,
        displayName: 'Money',
        tooltip: 'Стартовое значение денег забега',
    })
    Money: number = 150;

    @property({
        type: CCFloat,
        group: 'Jump Upgrades',
        displayName: 'Base Jump Height',
        tooltip: 'Высота прыжка без апгрейда (уровень 0)',
    })
    baseJumpHeight = 100;

    @property({
        type: CCFloat,
        group: 'Jump Upgrades',
        displayName: 'Upgraded Jump Height',
        tooltip: 'Максимальная высота прыжка с удержанием при апгрейде уровня 1+',
    })
    upgradedJumpHeight = 150;

    @property({
        type: CCFloat,
        group: 'Jump Upgrades',
        displayName: 'Double Jump Height',
    })
    doubleJumpHeight = 90;

    @property({
        type: CCFloat,
        group: 'Jump Upgrades',
        displayName: 'Double Jump Cooldown',
    })
    doubleJumpCooldown = 0.5;

    @property({
        type: CCFloat,
        group: 'Jump Upgrades',
        displayName: 'Glide Gravity Multiplier',
        tooltip: 'Множитель гравитации при парении на спуске (уровень 3). Меньше = дольше парит',
    })
    glideGravityMultiplier = 0.35;

    @property({
        type: CCFloat,
        displayName: 'Damage Slow Multiplier',
        tooltip: 'Во сколько раз снижается скорость игрока при уроне',
    })
    damageSlowMultiplier = 0.45;

    @property({
        type: CCFloat,
        displayName: 'Damage Slow Duration',
        tooltip: 'Сколько секунд длится временное замедление после урона',
    })
    damageSlowDuration = 1.1;

    @property({
        type: CCFloat,
        displayName: 'Damage Invulnerability Duration',
        tooltip: 'Защита от повторного срабатывания урона сразу после замедления',
    })
    damageInvulnerabilityDuration = 0.35;

    public canJump: boolean = false;

    private jumpUpgradeLevel = 0;
    private jumpHeight = 100;
    private isJumping = false;
    private jumpVelocity = 0;
    private groundY = 0;
    private isInDamage = false;
    private isInvulnerable = false;
    private isGameOver: boolean = false;
    private isJumpHeld = false;
    private jumpHoldTimer = 0;
    private minJumpVelocity = 0;
    private maxJumpVelocity = 0;
    private doubleJumpVelocity = 0;
    private canCutCurrentJump = false;
    private blockJumpPressUntilRelease = false;
    private normalSpeedX = 0;
    private speedPenaltyMultiplier = 1;
    private saleBoostMultiplier = 1;
    private speedPenaltyVersion = 0;
    private saleBoostVersion = 0;
    private invulnerabilityVersion = 0;
    private damageAnimationVersion = 0;
    private purchaseFeedbackAnimationVersion = 0;
    private airJumpsUsed = 0;
    private doubleJumpCooldownTimer = 0;
    private primaryJumpBoostActive = false;
    private isJumpInputHeld = false;
    private lastJumpPressFrame = -1;
    private lastJumpReleaseFrame = -1;
    private jumpStartFrame = -1;

    start() {
        this.applyRuntimeTuningOverride();
        this.normalSpeedX = this.speedX;
        this.groundY = this.node.position.y;
        this.syncJumpUpgradeFromSource();
        // After GameManager.onLoad/start — re-sync in case statics lagged behind scene reload.
        this.scheduleOnce(() => this.syncJumpUpgradeFromSource(), 0);

        input.on(Input.EventType.MOUSE_DOWN, this.onJumpPress, this);
        input.on(Input.EventType.TOUCH_START, this.onJumpPress, this);
        input.on(Input.EventType.MOUSE_UP, this.onJumpRelease, this);
        input.on(Input.EventType.TOUCH_END, this.onJumpRelease, this);
        input.on(Input.EventType.TOUCH_CANCEL, this.onJumpRelease, this);

        if (this.anim) {
            this.playIdleAnimation();
        }

        const collider = this.getComponent(Collider2D);
        if (collider) {
            collider.on(Contact2DType.BEGIN_CONTACT, this.onBeginContact, this);
        }
    }

    public applyJumpUpgrade(level: number) {
        this.jumpUpgradeLevel = Math.max(0, Math.min(JUMP_UPGRADE_MAX, Math.floor(level)));
        this.jumpHeight = this.resolvePrimaryJumpHeight();
        this.recalcJumpVelocities();
        this.resetAirJumpState();
    }

    public syncJumpUpgradeFromSource() {
        this.applyJumpUpgrade(GameManager.getJumpUpgradeLevel());
    }

    public getJumpUpgradeLevel() {
        return this.jumpUpgradeLevel;
    }

    public hasHighJump() {
        return this.jumpUpgradeLevel >= 1;
    }

    public hasDoubleJump() {
        return this.jumpUpgradeLevel >= 2;
    }

    public hasGlide() {
        return this.jumpUpgradeLevel >= 3;
    }

    public hasTripleJump() {
        return this.jumpUpgradeLevel >= 4;
    }

    private getMaxAirJumps() {
        this.syncJumpUpgradeLevelFromManager();

        if (this.hasTripleJump()) {
            return 2;
        }

        if (this.hasDoubleJump()) {
            return 1;
        }

        return 0;
    }

    private syncJumpUpgradeLevelFromManager() {
        const level = Math.max(0, Math.min(JUMP_UPGRADE_MAX, Math.floor(GameManager.getJumpUpgradeLevel())));
        if (level === this.jumpUpgradeLevel) {
            return;
        }

        this.jumpUpgradeLevel = level;
        this.jumpHeight = this.resolvePrimaryJumpHeight();
        this.recalcJumpVelocities();
    }

    private isAtGround() {
        return this.node.position.y <= this.groundY + 1;
    }

    private resolvePrimaryJumpHeight() {
        return this.hasHighJump() ? this.upgradedJumpHeight : this.baseJumpHeight;
    }

    private resolvePrimaryJumpVelocity() {
        return Math.sqrt(2 * this.gravity * this.resolvePrimaryJumpHeight());
    }

    private recalcJumpVelocities() {
        this.minJumpVelocity = Math.sqrt(2 * this.gravity * this.minJumpHeight);
        this.maxJumpVelocity = Math.sqrt(2 * this.gravity * this.jumpHeight);
        this.doubleJumpVelocity = Math.sqrt(2 * this.gravity * this.doubleJumpHeight);
    }

    private resetAirJumpState() {
        this.airJumpsUsed = 0;
        this.doubleJumpCooldownTimer = 0;
        this.primaryJumpBoostActive = false;
    }

    private applyRuntimeTuningOverride() {
        const runtimeTuning = GameManager.playerRuntimeTuning;
        if (!runtimeTuning) return;

        this.speedX = runtimeTuning.speedX;
        this.minJumpHeight = runtimeTuning.minJumpHeight;
        this.jumpHoldTime = runtimeTuning.jumpHoldTime;
        this.Money = runtimeTuning.Money;
    }

    private captureRuntimeTuning() {
        GameManager.playerRuntimeTuning = {
            speedX: this.normalSpeedX || this.speedX,
            jumpHeight: this.baseJumpHeight,
            minJumpHeight: this.minJumpHeight,
            jumpHoldTime: this.jumpHoldTime,
            Money: this.Money,
        };
    }

    onJumpPress(event?: EventTouch | EventMouse) {
        void event;

        if (this.isGameOver) return;
        if (this.blockJumpPressUntilRelease) return;
        if (SellBonusOverlay.isActive) return;
        if (ByeOverlay.isActive) return;
        if (!GameManager.gameStarted) return;
        if (GameManager.isGamePaused) return;
        if (!this.canJump) return;
        if (this.isInDamage) return;

        const frame = director.getTotalFrames();
        if (frame === this.lastJumpPressFrame) {
            return;
        }
        this.lastJumpPressFrame = frame;

        this.isJumpInputHeld = true;

        if (this.isJumping) {
            this.tryAirJump();
            return;
        }

        if (this.isAtGround()) {
            this.startJump(true);
        }
    }

    onJumpRelease() {
        const frame = director.getTotalFrames();
        if (frame === this.lastJumpReleaseFrame) {
            return;
        }
        this.lastJumpReleaseFrame = frame;

        this.isJumpInputHeld = false;
        this.blockJumpPressUntilRelease = false;

        const canCutJump = this.canCutCurrentJump
            && this.isJumpHeld
            && this.jumpHoldTimer > 0
            && frame !== this.jumpStartFrame;
        this.isJumpHeld = false;

        if (!this.isJumping) return;

        if (this.primaryJumpBoostActive && this.jumpHoldTimer <= 0) {
            this.primaryJumpBoostActive = false;
        }

        if (canCutJump && this.jumpVelocity > this.minJumpVelocity) {
            this.jumpVelocity = this.minJumpVelocity;
        }
    }

    jumpFromOverlay() {
        if (!GameManager.gameStarted) return;
        if (!this.canJump) return;
        if (this.isJumping || this.isInDamage) return;

        this.startJump(false);
    }

    public blockJumpUntilInputRelease() {
        this.blockJumpPressUntilRelease = true;
    }

    private tryAirJump() {
        this.syncJumpUpgradeLevelFromManager();

        if (!this.hasDoubleJump()) return;
        if (this.airJumpsUsed >= this.getMaxAirJumps()) return;
        if (this.doubleJumpCooldownTimer > 0) return;

        this.airJumpsUsed += 1;
        this.isJumpHeld = false;
        this.canCutCurrentJump = false;
        this.primaryJumpBoostActive = false;
        this.jumpHoldTimer = 0;
        this.jumpVelocity = this.doubleJumpVelocity;

        if (this.anim) {
            this.playJumpAnimation();
        }
    }

    private startJump(allowEarlyReleaseCut: boolean) {
        this.syncJumpUpgradeFromSource();

        const allowJumpCut = allowEarlyReleaseCut;
        this.isJumping = true;
        this.isJumpHeld = allowJumpCut;
        this.canCutCurrentJump = allowJumpCut;
        this.primaryJumpBoostActive = allowJumpCut;
        this.jumpHoldTimer = allowJumpCut ? this.jumpHoldTime : 0;
        this.jumpVelocity = this.resolvePrimaryJumpVelocity();
        this.airJumpsUsed = 0;
        this.doubleJumpCooldownTimer = 0;
        this.jumpStartFrame = director.getTotalFrames();

        if (this.anim) {
            this.playJumpAnimation();
        }
    }

    public playIdleAnimation() {
        this.playConfiguredClip(this.idleAnimationClip);
    }

    public playRunAnimation() {
        this.playConfiguredClip(this.runAnimationClip);
    }

    public playJumpAnimation() {
        this.playConfiguredClip(this.jumpAnimationClip);
    }

    private playConfiguredClip(clipName: string) {
        if (!this.anim?.isValid) {
            return false;
        }

        const clip = clipName.trim();
        if (!clip) {
            return false;
        }

        if (!this.anim.getState(clip)) {
            console.warn(`[Player] Animation clip "${clip}" not found.`);
            return false;
        }

        GameTime.applyToAnimation(this.anim);
        this.anim.play(clip);
        this.syncLocomotionAnimationSpeed();
        return true;
    }

    private getConfiguredClipState(clipName: string) {
        if (!this.anim?.isValid) {
            return null;
        }

        const clip = clipName.trim();
        if (!clip) {
            return null;
        }

        return this.anim.getState(clip) ?? null;
    }

    onBeginContact(selfCollider: Collider2D, otherCollider: Collider2D, contact: IPhysics2DContact | null) {
        const otherName = otherCollider.node.name;

        if (this.isNodeOrParentNamed(otherCollider.node, 'PoliceEnemy')) {
            if (SellBonusOverlay.isActive || ByeOverlay.isActive || BribeOverlay.isActive) {
                SellBonusOverlay.abortIfActive();
                ByeOverlay.abortIfActive();
            }

            if (BribeOverlay.isActive) {
                return;
            }

            const chaser = otherCollider.node.getComponent(PoliceChaser)
                ?? otherCollider.node.parent?.getComponent(PoliceChaser)
                ?? null;
            if (chaser?.isHoldingAfterBribe()) {
                return;
            }

            void BribeOverlay.handlePoliceCatch(this.node);
            return;
        }

        if (this.isNodeOrParentNamed(otherCollider.node, 'ObstaclePit')) {
            if (SellBonusOverlay.isActive || ByeOverlay.isActive || BribeOverlay.isActive) {
                return;
            }

            this.triggerSpeedPenaltyDamage();
            return;
        }

        if (otherName === 'PoliceFinishFront') {
            this.winScreen();
            return;
        }

        if (TutorialController.getInstance()?.handlePlayerContact(otherName)) {
            return;
        }
    }

    public triggerGameOver() {
        if (this.isGameOver) return;

        this.gameOver();
    }

    public triggerGameWin() {
        if (this.isGameOver) return;

        this.winScreen();
    }

    public triggerSpeedPenaltyDamage(): boolean {
        if (this.isInvulnerable || this.isGameOver) return false;
        if (SellBonusOverlay.isActive || ByeOverlay.isActive || BribeOverlay.isActive) return false;

        const restoreVersion = ++this.speedPenaltyVersion;
        const invulnerabilityVersion = ++this.invulnerabilityVersion;
        const safeMultiplier = Math.max(0, Math.min(1, this.damageSlowMultiplier));
        this.speedPenaltyMultiplier = safeMultiplier;
        this.isInDamage = true;
        this.isInvulnerable = true;
        this.recomputeSpeedX();
        this.playDamageAnimation();

        this.scheduleOnce(() => {
            if (this.speedPenaltyVersion !== restoreVersion) {
                return;
            }

            this.restoreSpeedPenaltyNow();
        }, Math.max(0, this.damageSlowDuration));

        this.scheduleOnce(() => {
            if (this.invulnerabilityVersion !== invulnerabilityVersion) {
                return;
            }

            this.isInvulnerable = false;
        }, Math.max(0, this.damageInvulnerabilityDuration));

        return true;
    }

    public clearSpeedPenaltyState() {
        this.speedPenaltyVersion++;
        this.restoreSpeedPenaltyNow();
    }

    public applySaleSpeedBoost(multiplier: number, durationSec: number) {
        if (this.isGameOver) {
            return;
        }

        const nextMult = Math.max(1, multiplier);
        const nextDuration = Math.max(0.05, durationSec);
        if (nextMult <= 1) {
            return;
        }

        // Keep the stronger boost; always refresh/extend the timer.
        this.saleBoostMultiplier = Math.max(this.saleBoostMultiplier, nextMult);
        const boostVersion = ++this.saleBoostVersion;
        this.recomputeSpeedX();

        this.scheduleOnce(() => {
            if (this.saleBoostVersion !== boostVersion) {
                return;
            }

            this.clearSaleSpeedBoost();
        }, nextDuration);
    }

    public clearSaleSpeedBoost() {
        this.saleBoostVersion++;
        this.saleBoostMultiplier = 1;
        this.recomputeSpeedX();
    }

    public syncLocomotionAnimationSpeed() {
        if (!this.anim?.isValid) {
            return;
        }

        const base = this.normalSpeedX > 0 ? this.normalSpeedX : this.speedX;
        const moveRatio = base > 0 ? this.speedX / base : 1;
        const playbackSpeed = Math.max(0.05, GameTime.scale * moveRatio);

        for (const clip of this.anim.clips) {
            const state = this.anim.getState(clip.name);
            if (state) {
                state.speed = playbackSpeed;
            }
        }
    }

    private restoreSpeedPenaltyNow() {
        this.speedPenaltyMultiplier = 1;
        this.isInDamage = false;
        this.recomputeSpeedX();

        if (!this.isGameOver && !this.isJumping && this.anim) {
            this.playRunAnimation();
        }
    }

    private recomputeSpeedX() {
        const base = this.normalSpeedX || this.speedX || 0;
        this.speedX = base * this.speedPenaltyMultiplier * this.saleBoostMultiplier;
        this.syncLocomotionAnimationSpeed();
    }

    public getSaleBoostMultiplier() {
        return this.saleBoostMultiplier;
    }

    public getNormalSpeedX() {
        return this.normalSpeedX || this.speedX;
    }

    private playDamageAnimation() {
        if (!this.anim) return;

        const version = ++this.damageAnimationVersion;
        if (!this.playConfiguredClip(this.damageAnimationClip)) {
            return;
        }

        this.anim.once(Animation.EventType.FINISHED, () => {
            if (this.damageAnimationVersion !== version) return;
            if (this.isGameOver || this.isJumping || !this.anim) return;

            this.playRunAnimation();
        });
    }

    public playPurchaseFeedbackAnimation() {
        if (!this.anim?.isValid) {
            return Promise.resolve();
        }

        const clipName = this.purchaseAnimationClip.trim();
        if (!clipName) {
            this.playRunAnimation();
            return Promise.resolve();
        }

        const state = this.anim.getState(clipName);
        if (!state?.clip) {
            console.warn(`[Player] Purchase animation clip "${clipName}" not found.`);
            this.playRunAnimation();
            return Promise.resolve();
        }

        const version = ++this.purchaseFeedbackAnimationVersion;
        this.playConfiguredClip(clipName);

        return new Promise<void>((resolve) => {
            let settled = false;

            const finish = () => {
                if (settled) {
                    return;
                }

                settled = true;
                this.anim?.off(Animation.EventType.FINISHED, onFinished, this);
                this.unschedule(onTimeout);

                if (
                    this.purchaseFeedbackAnimationVersion === version
                    && !this.isGameOver
                    && !this.isJumping
                    && this.anim?.isValid
                ) {
                    this.playRunAnimation();
                }

                resolve();
            };

            const onFinished = () => finish();
            const onTimeout = () => finish();

            this.anim!.once(Animation.EventType.FINISHED, onFinished, this);

            const duration = this.getConfiguredClipDuration(clipName);
            const isLooping = state.clip.wrapMode === AnimationClip.WrapMode.Loop
                || state.clip.wrapMode === AnimationClip.WrapMode.PingPong;

            if (isLooping || duration <= 0) {
                this.scheduleOnce(onTimeout, Math.max(0.05, duration > 0 ? duration : 0.05));
            } else {
                this.scheduleOnce(onTimeout, duration + 0.1);
            }
        });
    }

    private getConfiguredClipDuration(clipName: string) {
        const state = this.anim?.getState(clipName.trim());
        if (!state?.clip) {
            return 0;
        }

        const speed = Math.max(0.01, Math.abs(state.speed || state.clip.speed || 1));
        return state.clip.duration / speed;
    }

    public cancelPurchaseFeedbackAnimation() {
        this.purchaseFeedbackAnimationVersion++;
    }

    private isNodeOrParentNamed(node: Node | null, name: string) {
        let current = node;
        while (current) {
            if (current.name === name) return true;
            current = current.parent;
        }

        return false;
    }

    private gameOver() {
        SellBonusOverlay.abortIfActive();
        ByeOverlay.abortIfActive();
        BribeOverlay.abortIfActive();
        GameTime.reset();

        this.isGameOver = true;
        this.speedPenaltyVersion++;
        this.saleBoostVersion++;
        this.damageAnimationVersion++;
        this.purchaseFeedbackAnimationVersion++;
        this.speedPenaltyMultiplier = 1;
        this.saleBoostMultiplier = 1;
        this.recomputeSpeedX();
        GameManager.gameStarted = false;
        GameManager.resetRunProgression();
        this.isJumping = false;
        this.isJumpHeld = false;
        this.isJumpInputHeld = false;
        this.canCutCurrentJump = false;
        this.jumpVelocity = 0;
        this.syncJumpUpgradeFromSource();

        const collider = this.getComponent(Collider2D);
        if (collider) {
            collider.off(Contact2DType.BEGIN_CONTACT, this.onBeginContact, this);
        }

        if (this.gameOverPanel) {
            this.gameOverPanel.active = true;

            const ui = this.gameOverPanel.getComponent(GameOverUI);
            if (ui) {
                ui.show(0);
            }
        }

        if (this.anim) {
            this.playIdleAnimation();
        }
    }

    private winScreen() {
        SellBonusOverlay.abortIfActive();
        ByeOverlay.abortIfActive();
        BribeOverlay.abortIfActive();
        GameTime.reset();

        this.isGameOver = true;
        GameManager.gameStarted = false;
        this.saleBoostVersion++;
        this.speedPenaltyVersion++;
        this.speedPenaltyMultiplier = 1;
        this.saleBoostMultiplier = 1;
        this.recomputeSpeedX();
        this.isJumping = false;
        this.isJumpHeld = false;
        this.isJumpInputHeld = false;
        this.canCutCurrentJump = false;
        this.jumpVelocity = 0;

        if (this.winPanel) {
            this.winPanel.active = true;

            const ui = this.winPanel.getComponent(WinUI);
            if (ui) {
                ui.show();
            }
        }

        if (this.anim) {
            this.playIdleAnimation();
        }
    }

    update(deltaTime: number) {
        if (!GameManager.gameStarted || this.isGameOver || GameManager.isGamePaused) return;

        deltaTime = GameTime.delta(deltaTime);
        this.syncLocomotionAnimationSpeed();

        if (this.doubleJumpCooldownTimer > 0) {
            this.doubleJumpCooldownTimer = Math.max(0, this.doubleJumpCooldownTimer - deltaTime);
        }

        const pos = this.node.position;

        if (!this.isJumping && !this.isInDamage) {
            const current = this.getConfiguredClipState(this.runAnimationClip);
            if (this.anim && (!current || !current.isPlaying)) {
                this.playRunAnimation();
            }
        }

        if (this.isJumping) {
            if (this.primaryJumpBoostActive && this.isJumpHeld && this.jumpHoldTimer > 0) {
                this.jumpHoldTimer -= deltaTime;
                if (this.jumpHoldTimer <= 0) {
                    this.isJumpHeld = false;
                    this.primaryJumpBoostActive = false;
                }
            } else if (this.primaryJumpBoostActive) {
                this.isJumpHeld = false;
            }

            pos.y += this.jumpVelocity * deltaTime;

            const gravityMultiplier = this.resolveAirGravityMultiplier();
            this.jumpVelocity -= this.gravity * gravityMultiplier * deltaTime;

            if (pos.y <= this.groundY) {
                pos.y = this.groundY;
                this.land();
            }
        } else if (pos.y < this.groundY) {
            pos.y = this.groundY;
        }

        this.node.setPosition(new Vec3(pos.x, pos.y, pos.z));
    }

    private resolveAirGravityMultiplier() {
        this.syncJumpUpgradeLevelFromManager();

        if (!this.hasGlide() || !this.isJumping || !this.isJumpInputHeld) {
            return 1;
        }

        // Парение только на спуске, после пика прыжка
        if (this.jumpVelocity > 0) {
            return 1;
        }

        return Math.max(0.05, this.glideGravityMultiplier);
    }

    private land() {
        this.isJumping = false;
        this.isJumpHeld = false;
        this.isJumpInputHeld = false;
        this.canCutCurrentJump = false;
        this.primaryJumpBoostActive = false;
        this.jumpHoldTimer = 0;
        this.jumpVelocity = 0;
        this.jumpStartFrame = -1;

        if (this.airJumpsUsed > 0) {
            this.doubleJumpCooldownTimer = Math.max(0, this.doubleJumpCooldown);
        }

        this.airJumpsUsed = 0;
    }

    onDestroy() {
        this.captureRuntimeTuning();

        input.off(Input.EventType.MOUSE_DOWN, this.onJumpPress, this);
        input.off(Input.EventType.TOUCH_START, this.onJumpPress, this);
        input.off(Input.EventType.MOUSE_UP, this.onJumpRelease, this);
        input.off(Input.EventType.TOUCH_END, this.onJumpRelease, this);
        input.off(Input.EventType.TOUCH_CANCEL, this.onJumpRelease, this);
        const collider = this.getComponent(Collider2D);
        if (collider) collider.off(Contact2DType.BEGIN_CONTACT, this.onBeginContact, this);
    }
}
