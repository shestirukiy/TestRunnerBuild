import { _decorator, Component, Node, find, input, Input, EventMouse, EventTouch } from 'cc';
import { GameManager } from './GameManager';
import { Player } from './Player';
const { ccclass, property } = _decorator;

@ccclass('TutorialController')
export class TutorialController extends Component {
    public static instance: TutorialController | null = null;
    private static nextRunJumpTutorialOverride: boolean | null = null;

    @property({
        displayName: 'Enable Jump Tutorial',
        tooltip: 'Если включено, PauseTrigger покажет JumpOverlay. Если выключено, игрок сразу может прыгать без обучения.'
    })
    enableJumpTutorial = true;

    @property({
        displayName: 'Repeat Tutorial After Restart',
        tooltip: 'Если выключено, после рестарта jump-туториал больше не показывается, даже если Enable Jump Tutorial включён.'
    })
    repeatTutorialAfterRestart = true;

    @property(Node)
    player: Node | null = null;

    @property(Node)
    startOverlay: Node | null = null;

    @property(Node)
    jumpOverlay: Node | null = null;

    onLoad() {
        TutorialController.instance = this;

        if (TutorialController.nextRunJumpTutorialOverride !== null) {
            this.enableJumpTutorial = TutorialController.nextRunJumpTutorialOverride;
            TutorialController.nextRunJumpTutorialOverride = null;
        }

        const startOverlay = this.getStartOverlay();
        startOverlay?.setPosition(0, 0, 0);

        const jumpOverlay = this.getJumpOverlay();
        if (jumpOverlay) {
            jumpOverlay.active = false;
        }
    }

    onEnable() {
        input.on(Input.EventType.TOUCH_START, this.onTutorialInput, this);
        input.on(Input.EventType.MOUSE_DOWN, this.onTutorialInput, this);
    }

    onDisable() {
        input.off(Input.EventType.TOUCH_START, this.onTutorialInput, this);
        input.off(Input.EventType.MOUSE_DOWN, this.onTutorialInput, this);
    }

    onDestroy() {
        if (TutorialController.instance === this) {
            TutorialController.instance = null;
        }
    }

    public static getInstance(): TutorialController | null {
        if (TutorialController.instance && TutorialController.instance.isValid) {
            return TutorialController.instance;
        }

        const controller = find('Canvas')?.getComponentInChildren(TutorialController)
            ?? find('TutorialController')?.getComponent(TutorialController)
            ?? null;
        TutorialController.instance = controller;
        return controller;
    }

    public static prepareForGameRestart() {
        const controller = TutorialController.getInstance();
        if (!controller) return;

        TutorialController.nextRunJumpTutorialOverride = controller.repeatTutorialAfterRestart
            ? controller.enableJumpTutorial
            : false;
    }

    public static isJumpTutorialEnabledForRun() {
        const controller = TutorialController.getInstance();
        return controller ? controller.enableJumpTutorial : true;
    }

    public startGame() {
        const startOverlay = this.getStartOverlay();
        if (startOverlay) {
            startOverlay.active = false;
        }

        if (!GameManager.gameStarted) {
            GameManager.gameStarted = true;
            GameManager.isGamePaused = false;
        }

        GameManager.getInstance()?.beginRun();

        const player = this.getPlayer();
        if (player) {
            player.canJump = !this.enableJumpTutorial;
            player.blockJumpUntilInputRelease();
            player.playRunAnimation();
        }
    }

    public handlePlayerContact(otherName: string): boolean {
        if (otherName !== 'PauseTrigger') {
            return false;
        }

        return this.requestJumpTutorial();
    }

    public requestJumpTutorial(): boolean {
        const player = this.getPlayer();
        if (!player) return false;

        if (!this.enableJumpTutorial) {
            player.canJump = true;
            return true;
        }

        const jumpOverlay = this.getJumpOverlay();
        if (!jumpOverlay) {
            return false;
        }

        GameManager.isGamePaused = true;
        this.showOverlay(jumpOverlay);

        return true;
    }

    public completeJumpTutorial() {
        const jumpOverlay = this.getJumpOverlay();
        if (jumpOverlay) {
            jumpOverlay.active = false;
        }

        GameManager.isGamePaused = false;
        const player = this.getPlayer();
        if (player) {
            player.canJump = true;
            player.jumpFromOverlay();
        }
    }

    private onTutorialInput(event?: EventTouch | EventMouse) {
        void event;

        const jumpOverlay = this.getJumpOverlay();
        if (jumpOverlay?.activeInHierarchy) {
            this.completeJumpTutorial();
            return;
        }

        const startOverlay = this.getStartOverlay();
        if (startOverlay?.activeInHierarchy && !GameManager.gameStarted) {
            this.startGame();
        }
    }

    private getPlayer(): Player | null {
        return this.player?.getComponent(Player) ?? GameManager.getPlayer();
    }

    private getStartOverlay(): Node | null {
        if (this.startOverlay && this.startOverlay.isValid) {
            return this.startOverlay;
        }

        this.startOverlay = find('Canvas/Overlay') ?? this.findNodeInCanvas('Overlay');
        return this.startOverlay;
    }

    private getJumpOverlay(): Node | null {
        if (this.jumpOverlay && this.jumpOverlay.isValid) {
            return this.jumpOverlay;
        }

        this.jumpOverlay = find('Canvas/OverlayJUMP') ?? this.findNodeInCanvas('OverlayJUMP');
        return this.jumpOverlay;
    }

    private findNodeInCanvas(name: string): Node | null {
        const canvas = find('Canvas');
        if (!canvas) return null;

        return this.findNodeByName(canvas, name);
    }

    private findNodeByName(node: Node, name: string): Node | null {
        if (node.name === name) {
            return node;
        }

        for (const child of node.children) {
            const found = this.findNodeByName(child, name);
            if (found) {
                return found;
            }
        }

        return null;
    }

    private showOverlay(overlay: Node) {
        const canvas = find('Canvas');
        let parent = overlay.parent;
        while (parent && parent !== canvas) {
            parent.active = true;
            parent = parent.parent;
        }

        overlay.active = true;
        overlay.setPosition(0, 0, 0);

        if (overlay.parent) {
            overlay.setSiblingIndex(overlay.parent.children.length - 1);
        }
    }
}
