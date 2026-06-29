import { _decorator, Component, director } from 'cc';
import { ByeOverlay } from './ByeOverlay';
import { GameManager } from './GameManager';
import { GameTime } from './GameTime';
import { SellBonusOverlay } from './SellBonusOverlay';
import { TutorialController } from './TutorialController';
const { ccclass } = _decorator;

@ccclass('RestartButton')
export class RestartButton extends Component {

    onClick() {
        ByeOverlay.isActive = false;
        SellBonusOverlay.isActive = false;
        GameTime.reset();
        TutorialController.prepareForGameRestart();
        GameManager.resetGameState();

        const sceneName = director.getScene()?.name ?? 'Level1';
        director.loadScene(sceneName);
    }
}
