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

    update(deltaTime: number) {
        if (!GameManager.gameStarted || GameManager.isGamePaused) return;

        const pos = this.node.position;
        this.node.setPosition(new Vec3(pos.x - this.speedX * GameTime.delta(deltaTime), pos.y, pos.z));
    }
}
