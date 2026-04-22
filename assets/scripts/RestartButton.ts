import { _decorator, Component, director } from 'cc';
import { GameManager } from './GameManager';
import { Player } from './Player';
const { ccclass } = _decorator;

@ccclass('RestartButton')
export class RestartButton extends Component {

    // вызывается автоматически при клике/тапе на кнопку
    onClick() {
        const player = director.getScene()?.getComponentsInChildren(Player)[0] ?? null;
        if (player) {
            GameManager.playerRuntimeTuning = {
                speedX: player.speedX,
                jumpHeight: player.jumpHeight,
                minJumpHeight: player.minJumpHeight,
                jumpHoldTime: player.jumpHoldTime,
                Money: player.Money,
            };
        }

        director.loadScene('Level1');
    }
}
