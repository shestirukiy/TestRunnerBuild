import { _decorator, Component, Node, Vec3, input, Input, EventMouse, EventTouch, Animation, Collider2D, Contact2DType, IPhysics2DContact, CCFloat, CCInteger } from 'cc';
import { GameManager } from './GameManager';
import { GameTime } from './GameTime';
import { GameOverUI } from './GameOverUI';
import { ScoreManager } from './ScoreManager';
import { WinUI } from './WinUI';
import { TutorialController } from './TutorialController';
import { SellBonusOverlay } from './SellBonusOverlay';
const { ccclass, property } = _decorator;

@ccclass('Player')
export class Player extends Component {

    @property({
        type: CCFloat,
        displayName: 'Speed X',
        tooltip: '�������� ��������� ������ ����� �� ��� X'
    })
    speedX = 300;                            // скорость движения

    @property(Animation)
    anim: Animation | null = null;          // анимация персонажа

    @property(Node)
    winPanel: Node | null = null;           // нода панели победы

    @property(ScoreManager)
    scoreManager: ScoreManager | null = null; // ссылка на менеджер очков

    @property(Node)
    gameOverPanel: Node | null = null;      // нода панели Game Over

    @property({
        type: CCFloat,
        displayName: 'Jump Height',
        tooltip: '������������ ������ ������ ��� ������ ��������� �������'
    })
    jumpHeight = 150;                        // максимальная высота прыжка
    @property({
        type: CCFloat,
        displayName: 'Min Jump Height',
        tooltip: '����������� ������ ������, ���� ��������� ������� ����� ������'
    })
    minJumpHeight = 70;                      // минимальная высота прыжка при быстром отпускании
    @property({
        type: CCFloat,
        displayName: 'Jump Hold Time',
        tooltip: '������������ �����, � ������� �������� ��������� ����������� ������ ������'
    })
    jumpHoldTime = 0.18;                     // сколько можно удерживать прыжок для набора высоты
    @property({
        type: CCInteger,
        displayName: 'Money',
        tooltip: '���������� ����� ��� �����, � ������� ����� �������� �����'
    })
    Money: number = 150;                     // стартовое значение денег/очков игрока

    @property({
        type: CCFloat,
        displayName: 'Damage Slow Multiplier',
        tooltip: 'Во сколько раз снижается скорость игрока при уроне'
    })
    damageSlowMultiplier = 0.45;

    @property({
        type: CCFloat,
        displayName: 'Damage Slow Duration',
        tooltip: 'Сколько секунд длится временное замедление после урона'
    })
    damageSlowDuration = 1.1;

    @property({
        type: CCFloat,
        displayName: 'Damage Invulnerability Duration',
        tooltip: 'Защита от повторного срабатывания урона сразу после замедления'
    })
    damageInvulnerabilityDuration = 0.35;

    // внутренние состояния
    private isJumping = false;
    private jumpVelocity = 0;
    private groundY = 0;
    private isInDamage = false;
    private isInvulnerable = false;
    private isGameOver: boolean = false;
    public canJump: boolean = false;
    private isJumpHeld = false;
    private jumpHoldTimer = 0;
    private readonly gravity = 2000;
    private minJumpVelocity = 0;
    private maxJumpVelocity = 0;
    private canCutCurrentJump = false;
    private blockJumpPressUntilRelease = false;
    private normalSpeedX = 0;
    private speedPenaltyVersion = 0;
    private damageAnimationVersion = 0;

    start() {
        this.applyRuntimeTuningOverride();
        this.normalSpeedX = this.speedX;
        this.groundY = this.node.position.y;
        this.minJumpVelocity = Math.sqrt(2 * this.gravity * this.minJumpHeight);
        this.maxJumpVelocity = Math.sqrt(2 * this.gravity * this.jumpHeight);

        input.on(Input.EventType.MOUSE_DOWN, this.onJumpPress, this);
        input.on(Input.EventType.TOUCH_START, this.onJumpPress, this);
        input.on(Input.EventType.MOUSE_UP, this.onJumpRelease, this);
        input.on(Input.EventType.TOUCH_END, this.onJumpRelease, this);
        input.on(Input.EventType.TOUCH_CANCEL, this.onJumpRelease, this);

        // дефолтная анимация Idle
        if (this.anim) this.anim.play('GopIdleAnim');

        // подписка на коллизии
        const collider = this.getComponent(Collider2D);
        if (collider) {
            collider.on(Contact2DType.BEGIN_CONTACT, this.onBeginContact, this);
        }
    }

    private applyRuntimeTuningOverride() {
        const runtimeTuning = GameManager.playerRuntimeTuning;
        if (!runtimeTuning) return;

        this.speedX = runtimeTuning.speedX;
        this.jumpHeight = runtimeTuning.jumpHeight;
        this.minJumpHeight = runtimeTuning.minJumpHeight;
        this.jumpHoldTime = runtimeTuning.jumpHoldTime;
        this.Money = runtimeTuning.Money;
    }

    private captureRuntimeTuning() {
        GameManager.playerRuntimeTuning = {
            speedX: this.normalSpeedX || this.speedX,
            jumpHeight: this.jumpHeight,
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
        if (!GameManager.gameStarted) return;
        if (GameManager.isGamePaused) return;
        if (!this.canJump) return;
        if (this.isJumping || this.isInDamage) return;

        this.startJump(true);
    }

    onJumpRelease() {
        this.blockJumpPressUntilRelease = false;

        const canCutJump = this.canCutCurrentJump && this.isJumpHeld && this.jumpHoldTimer > 0;
        this.isJumpHeld = false;

        if (!this.isJumping) return;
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

    private startJump(allowEarlyReleaseCut: boolean) {
        this.isJumping = true;
        this.isJumpHeld = true;
        this.canCutCurrentJump = allowEarlyReleaseCut;
        this.jumpHoldTimer = this.jumpHoldTime;
        this.jumpVelocity = this.maxJumpVelocity;

        if (this.anim) {
            this.anim.play('GopJumpAnim');
        }
    }

    onBeginContact(selfCollider: Collider2D, otherCollider: Collider2D, contact: IPhysics2DContact | null) {
    const otherName = otherCollider.node.name;

    // контакт с копом → game over
    if (this.isNodeOrParentNamed(otherCollider.node, 'PoliceEnemy')) {
        this.triggerGameOver();
        return;
    }

    // контакт с ямой → урон-замедление, без мгновенного проигрыша
    if (this.isNodeOrParentNamed(otherCollider.node, 'ObstaclePit')) {
        this.triggerSpeedPenaltyDamage();
        return;
    }

    // контакт с финишем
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

    public triggerSpeedPenaltyDamage(): boolean {
        if (this.isInvulnerable || this.isGameOver) return false;

        const version = ++this.speedPenaltyVersion;
        const safeMultiplier = Math.max(0, Math.min(1, this.damageSlowMultiplier));
        this.speedX = this.normalSpeedX * safeMultiplier;
        this.isInDamage = true;
        this.isInvulnerable = true;
        this.playDamageAnimation();

        this.scheduleOnce(() => {
            if (this.speedPenaltyVersion !== version) return;

            this.speedX = this.normalSpeedX;
            this.isInDamage = false;
            if (!this.isGameOver && !this.isJumping && this.anim) {
                this.anim.play('GopRunAnim');
            }
        }, Math.max(0, this.damageSlowDuration));

        this.scheduleOnce(() => {
            if (this.speedPenaltyVersion !== version) return;

            this.isInvulnerable = false;
        }, Math.max(0, this.damageInvulnerabilityDuration));

        return true;
    }

    public getNormalSpeedX() {
        return this.normalSpeedX || this.speedX;
    }

    private playDamageAnimation() {
        if (!this.anim) return;

        const version = ++this.damageAnimationVersion;
        this.anim.play('GopDamageAnim');
        this.anim.once(Animation.EventType.FINISHED, () => {
            if (this.damageAnimationVersion !== version) return;
            if (this.isGameOver || this.isJumping || !this.anim) return;

            this.anim.play('GopRunAnim');
        });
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
    this.isGameOver = true;
    this.speedPenaltyVersion++;
    this.damageAnimationVersion++;
    this.speedX = this.normalSpeedX || this.speedX;
    GameManager.gameStarted = false;
    this.isJumping = false;
    this.isJumpHeld = false;
    this.canCutCurrentJump = false;
    this.jumpVelocity = 0;

        //  ОТПИСКА ОТ КОЛЛИЗИЙ
    const collider = this.getComponent(Collider2D);
    if (collider) {
        collider.off(Contact2DType.BEGIN_CONTACT, this.onBeginContact, this);
    }

    if (this.gameOverPanel) {
        this.gameOverPanel.active = true;

        const ui = this.gameOverPanel.getComponent(GameOverUI);
        if (ui) {
            ui.show(0);  // можно передать что угодно, оно не используется
        }
    }

    if (this.anim) {
        this.anim.play('GopIdleAnim');
    }
}


private winScreen() {
    // остановить игру
    this.isGameOver = true;  // используем тот же флаг
    GameManager.gameStarted = false;
    this.isJumping = false;
    this.isJumpHeld = false;
    this.canCutCurrentJump = false;
    this.jumpVelocity = 0;

    // показать WinPanel
    if (this.winPanel) {
        this.winPanel.active = true;

        const ui = this.winPanel.getComponent(WinUI);
        if (ui) {
            ui.show();  // анимация счёта
        }
    }

    // idle анимация
    if (this.anim) {
        this.anim.play('GopIdleAnim');  // или специальную "victory anim"
    }
}

update(deltaTime: number) {
    if (!GameManager.gameStarted || this.isGameOver || GameManager.isGamePaused) return;

    deltaTime = GameTime.delta(deltaTime);

    const pos = this.node.position;

    // 🔥 ВКЛЮЧАЕМ БЕГ, ЕСЛИ ОН НЕ ПРЫГАЕТ
    if (!this.isJumping && !this.isInDamage) {
        const current = this.anim?.getState('GopRunAnim');
        if (this.anim && (!current || !current.isPlaying)) {
            this.anim.play('GopRunAnim');
        }
    }

    if (this.isJumping) {
        if (this.isJumpHeld && this.jumpHoldTimer > 0) {
            this.jumpHoldTimer -= deltaTime;
            if (this.jumpHoldTimer <= 0) {
                this.isJumpHeld = false;
            }
        } else {
            this.isJumpHeld = false;
        }

        pos.y += this.jumpVelocity * deltaTime;
        this.jumpVelocity -= this.gravity * deltaTime;

        if (pos.y <= this.groundY) {
            pos.y = this.groundY;
            this.isJumping = false;
            this.isJumpHeld = false;
            this.canCutCurrentJump = false;
            this.jumpHoldTimer = 0;
            this.jumpVelocity = 0;
        }
    }

    this.node.setPosition(new Vec3(pos.x, pos.y, pos.z));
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

