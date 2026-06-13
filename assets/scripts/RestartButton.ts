import { _decorator, Component, director } from 'cc';
import { GameManager } from './GameManager';
import { TutorialController } from './TutorialController';
const { ccclass } = _decorator;

@ccclass('RestartButton')
export class RestartButton extends Component {

    // вызывается автоматически при клике/тапе на кнопку
    onClick() {
        TutorialController.prepareForGameRestart();
        GameManager.resetGameState();

        director.loadScene('Level1');
    }
}
