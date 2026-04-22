import { _decorator, Component, Node, Vec3, input, Input, EventMouse, EventTouch, Animation, Collider2D, Contact2DType, IPhysics2DContact, CCFloat, CCInteger, Prefab, instantiate, find } from 'cc';
import { GameManager } from './GameManager'; 
import { GameOverUI } from './GameOverUI';  
import { ScoreManager } from './ScoreManager';
import { WinUI } from './WinUI';
const { ccclass, property } = _decorator;

@ccclass('Player')
export class Player extends Component {

    @property({
        type: CCFloat,
        displayName: 'Speed X',
        tooltip: 'Скорость прокрутки уровня назад по оси X'
    })
    speedX = 300;                            // СЃРєРѕСЂРѕСЃС‚СЊ РґРІРёР¶РµРЅРёСЏ

    @property(Animation)
    anim: Animation | null = null;          // Р°РЅРёРјР°С†РёСЏ РїРµСЂСЃРѕРЅР°Р¶Р°

    @property(Node)
    winPanel: Node | null = null;           // РЅРѕРґР° РїР°РЅРµР»Рё РїРѕР±РµРґС‹

    @property(ScoreManager)
    scoreManager: ScoreManager | null = null; // СЃСЃС‹Р»РєР° РЅР° РјРµРЅРµРґР¶РµСЂ РѕС‡РєРѕРІ

    @property(Node)
    gameOverPanel: Node | null = null;      // РЅРѕРґР° РїР°РЅРµР»Рё Game Over

    @property(Node)
    jumpOverlay: Node | null = null;        // РѕРІРµСЂР»РµР№, РєРѕС‚РѕСЂС‹Р№ РїРѕРєР°Р·С‹РІР°РµС‚СЃСЏ РїРµСЂРµРґ РїСЂС‹Р¶РєРѕРј РёР· С‚СЂРёРіРіРµСЂР°

    @property(Prefab)
    heartPrefab: Prefab | null = null;      // РїСЂРµС„Р°Р± СЃРµСЂРґРµС‡РєР° РґР»СЏ UI

    @property(Node)
    heartContainer: Node | null = null;     // РєРѕРЅС‚РµР№РЅРµСЂ, РіРґРµ Р±СѓРґСѓС‚ Р»РµР¶Р°С‚СЊ СЃРµСЂРґС†Р°

    @property({
        type: CCFloat,
        displayName: 'Heart Spacing',
        tooltip: 'Расстояние между сердцами по оси X'
    })
    heartSpacing = 48;                      // С€Р°Рі РјРµР¶РґСѓ СЃРµСЂРґС†Р°РјРё

    @property({
        type: CCFloat,
        displayName: 'Heart Start X',
        tooltip: 'Смещение первого сердца по оси X внутри контейнера'
    })
    heartStartX = 0;                        // СЃС‚Р°СЂС‚РѕРІРѕРµ СЃРјРµС‰РµРЅРёРµ СЃРµСЂРґРµС†

    @property({
        type: CCFloat,
        displayName: 'Heart Start Y',
        tooltip: 'Смещение первого сердца по оси Y внутри контейнера'
    })
    heartStartY = 0;                        // СЃС‚Р°СЂС‚РѕРІРѕРµ СЃРјРµС‰РµРЅРёРµ СЃРµСЂРґРµС† РїРѕ Y

    @property({
        type: CCFloat,
        displayName: 'Jump Height',
        tooltip: 'Максимальная высота прыжка при полном удержании нажатия'
    })
    jumpHeight = 150;                        // РјР°РєСЃРёРјР°Р»СЊРЅР°СЏ РІС‹СЃРѕС‚Р° РїСЂС‹Р¶РєР°
    @property({
        type: CCFloat,
        displayName: 'Min Jump Height',
        tooltip: 'Минимальная высота прыжка, если отпустить нажатие очень быстро'
    })
    minJumpHeight = 70;                      // РјРёРЅРёРјР°Р»СЊРЅР°СЏ РІС‹СЃРѕС‚Р° РїСЂС‹Р¶РєР° РїСЂРё Р±С‹СЃС‚СЂРѕРј РѕС‚РїСѓСЃРєР°РЅРёРё
    @property({
        type: CCFloat,
        displayName: 'Jump Hold Time',
        tooltip: 'Максимальное время, в течение которого удержание увеличивает высоту прыжка'
    })
    jumpHoldTime = 0.18;                     // СЃРєРѕР»СЊРєРѕ РјРѕР¶РЅРѕ СѓРґРµСЂР¶РёРІР°С‚СЊ РїСЂС‹Р¶РѕРє РґР»СЏ РЅР°Р±РѕСЂР° РІС‹СЃРѕС‚С‹
    @property({
        type: CCInteger,
        displayName: 'Money',
        tooltip: 'Количество денег или очков, с которым игрок начинает забег'
    })
    Money: number = 150;                     // СЃС‚Р°СЂС‚РѕРІРѕРµ Р·РЅР°С‡РµРЅРёРµ РґРµРЅРµРі/РѕС‡РєРѕРІ РёРіСЂРѕРєР°

    @property({
        type: CCInteger,
        displayName: 'Lives',
        tooltip: 'Максимальное количество жизней игрока в начале забега'
    })
    lives = 3;                              // СЃС‚Р°СЂС‚РѕРІРѕРµ РєРѕР»РёС‡РµСЃС‚РІРѕ Р¶РёР·РЅРµР№ РёРіСЂРѕРєР°

    // РІРЅСѓС‚СЂРµРЅРЅРёРµ СЃРѕСЃС‚РѕСЏРЅРёСЏ
    private isJumping = false;
    private jumpVelocity = 0;
    private groundY = 0;
    private isInDamage = false;
    private isInvulnerable = false;
    private damageHandlerAttached = false; // Р·Р°С‰РёС‚Р° РѕС‚ РїРѕРІС‚РѕСЂРЅРѕРіРѕ СЃР»СѓС€Р°С‚РµР»СЏ
    private isGameOver: boolean = false;
    public canJump: boolean = false;
    private currentLives = 0;
    private isJumpHeld = false;
    private jumpHoldTimer = 0;
    private readonly gravity = 2000;
    private minJumpVelocity = 0;
    private maxJumpVelocity = 0;
    private canCutCurrentJump = false;
    private spawnedHearts: Node[] = [];

    start() {
        this.applyRuntimeTuningOverride();
        this.currentLives = Math.max(0, Math.floor(this.lives));
        this.buildHearts();
        this.groundY = this.node.position.y;
        this.minJumpVelocity = Math.sqrt(2 * this.gravity * this.minJumpHeight);
        this.maxJumpVelocity = Math.sqrt(2 * this.gravity * this.jumpHeight);

        input.on(Input.EventType.MOUSE_DOWN, this.onJumpPress, this);
        input.on(Input.EventType.TOUCH_START, this.onJumpPress, this);
        input.on(Input.EventType.MOUSE_UP, this.onJumpRelease, this);
        input.on(Input.EventType.TOUCH_END, this.onJumpRelease, this);
        input.on(Input.EventType.TOUCH_CANCEL, this.onJumpRelease, this);

        // РґРµС„РѕР»С‚РЅР°СЏ Р°РЅРёРјР°С†РёСЏ Idle
        if (this.anim) this.anim.play('GopIdleAnim');

        // РїРѕРґРїРёСЃРєР° РЅР° РєРѕР»Р»РёР·РёРё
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
        this.lives = runtimeTuning.lives;
    }

    private captureRuntimeTuning() {
        GameManager.playerRuntimeTuning = {
            speedX: this.speedX,
            jumpHeight: this.jumpHeight,
            minJumpHeight: this.minJumpHeight,
            jumpHoldTime: this.jumpHoldTime,
            Money: this.Money,
            lives: this.lives,
        };
    }

    private resolveHeartContainer(): Node | null {
        return this.heartContainer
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

        if (this.heartPrefab) {
            for (let i = 0; i < this.currentLives; i++) {
                const heart = instantiate(this.heartPrefab);
                heart.setParent(container);
                heart.setPosition(new Vec3(this.heartStartX + i * this.heartSpacing, this.heartStartY, 0));
                this.spawnedHearts.push(heart);
            }
        }

        this.removeLegacyHeartNode();
    }

    onJumpPress(event?: EventTouch | EventMouse) {
        void event;

        if (this.isGameOver) return;
        if (!GameManager.gameStarted) return;
        if (GameManager.isGamePaused) return;
        if (!this.canJump) return;
        if (this.isJumping || this.isInDamage) return;

        this.startJump(true);
    }

    onJumpRelease() {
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

    // РєРѕРЅС‚Р°РєС‚ СЃ РІСЂР°РіРѕРј в†’ DAMAGE
    if (otherName === 'PoliceEnemy' && !this.isInDamage) {
        const didTakeDamage = this.takeDamage();
        if (!didTakeDamage) {
            return;
        }

        this.isInDamage = true;

        if (this.anim) {
            this.anim.play('GopDamageAnim');

            if (!this.damageHandlerAttached) {
                const finishedHandler = () => {
                    if (!this.isGameOver && this.anim) {
                        this.anim.play('GopRunAnim');
                    }
                    this.isInDamage = false;
                    this.anim!.off(Animation.EventType.FINISHED, finishedHandler);
                    this.damageHandlerAttached = false;
                };
                this.anim.on(Animation.EventType.FINISHED, finishedHandler);
                this.damageHandlerAttached = true;
            }
        }
    }

    // РєРѕРЅС‚Р°РєС‚ СЃ С„РёРЅРёС€РµРј
    if (otherName === 'PoliceFinishFront') {
        this.winScreen();
        return;
    }

    // РєРѕРЅС‚Р°РєС‚ СЃ PauseTrigger
    if (otherName === 'PauseTrigger') {
        GameManager.isGamePaused = true;

        if (this.jumpOverlay) {
            this.jumpOverlay.active = true;
        }

        return;
    }
}

    private takeDamage(): boolean {
        if (this.isInvulnerable || this.isGameOver) return false;
        if (this.currentLives <= 0) return false;

        this.currentLives--;

        const heart = this.spawnedHearts.pop();
        if (heart && heart.isValid) {
            heart.destroy();
        }

        // РµСЃР»Рё Р¶РёР·РЅРё РєРѕРЅС‡РёР»РёСЃСЊ в†’ game over
        if (this.currentLives <= 0) {
            this.gameOver();
            return false;
        }

        // РєРѕСЂРѕС‚РєР°СЏ РЅРµСѓСЏР·РІРёРјРѕСЃС‚СЊ
        this.isInvulnerable = true;
        this.scheduleOnce(() => {
            this.isInvulnerable = false;
        }, 1);
        return true;
    }

private gameOver() {
    this.isGameOver = true;
    GameManager.gameStarted = false;
    this.isJumping = false;
    this.isJumpHeld = false;
    this.canCutCurrentJump = false;
    this.jumpVelocity = 0;
    this.clearHearts();

        //  РћРўРџРРЎРљРђ РћРў РљРћР›Р›РР—РР™
    const collider = this.getComponent(Collider2D);
    if (collider) {
        collider.off(Contact2DType.BEGIN_CONTACT, this.onBeginContact, this);
    }

    if (this.gameOverPanel) {
        this.gameOverPanel.active = true;

        const ui = this.gameOverPanel.getComponent(GameOverUI);
        if (ui) {
            ui.show(0);  // РјРѕР¶РЅРѕ РїРµСЂРµРґР°С‚СЊ С‡С‚Рѕ СѓРіРѕРґРЅРѕ, РѕРЅРѕ РЅРµ РёСЃРїРѕР»СЊР·СѓРµС‚СЃСЏ
        }
    }

    if (this.anim) {
        this.anim.play('GopIdleAnim');
    }
}


private winScreen() {
    // РѕСЃС‚Р°РЅРѕРІРёС‚СЊ РёРіСЂСѓ
    this.isGameOver = true;  // РёСЃРїРѕР»СЊР·СѓРµРј С‚РѕС‚ Р¶Рµ С„Р»Р°Рі
    GameManager.gameStarted = false;
    this.isJumping = false;
    this.isJumpHeld = false;
    this.canCutCurrentJump = false;
    this.jumpVelocity = 0;
    this.clearHearts();

    // РїРѕРєР°Р·Р°С‚СЊ WinPanel
    if (this.winPanel) {
        this.winPanel.active = true;

        const ui = this.winPanel.getComponent(WinUI);
        if (ui) {
            ui.show();  // Р°РЅРёРјР°С†РёСЏ СЃС‡С‘С‚Р°
        }
    }

    // idle Р°РЅРёРјР°С†РёСЏ
    if (this.anim) {
        this.anim.play('GopIdleAnim');  // РёР»Рё СЃРїРµС†РёР°Р»СЊРЅСѓСЋ "victory anim"
    }
}

update(deltaTime: number) {
    if (!GameManager.gameStarted || this.isGameOver || GameManager.isGamePaused) return;

    const pos = this.node.position;

    // рџ”Ґ Р’РљР›Р®Р§РђР•Рњ Р‘Р•Р“, Р•РЎР›Р РћРќ РќР• РџР Р«Р“РђР•Рў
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

    private clearHearts() {
        for (const heart of this.spawnedHearts) {
            if (heart && heart.isValid) {
                heart.destroy();
            }
        }
        this.spawnedHearts.length = 0;
    }

    private removeLegacyHeartNode() {
        const legacyHeart = find('Heart1');
        if (legacyHeart && legacyHeart.isValid) {
            legacyHeart.destroy();
        }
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

