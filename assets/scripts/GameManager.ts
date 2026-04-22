// GameManager.ts
import { _decorator, Component } from 'cc';
const { ccclass } = _decorator;

export type PlayerRuntimeTuning = {
    speedX: number;
    jumpHeight: number;
    minJumpHeight: number;
    jumpHoldTime: number;
    Money: number;
    lives: number;
};

@ccclass('GameManager')
export class GameManager extends Component {
    // статус игры
    public static gameStarted: boolean = false;

    // глобальная пауза
    public static isGamePaused: boolean = true;

    // временно хранит тюнинг Player между перезагрузками сцены
    public static playerRuntimeTuning: PlayerRuntimeTuning | null = null;

    // метод для сброса состояния игры
    public static resetGameState() {
        GameManager.gameStarted = false;
        GameManager.isGamePaused = true;
    }
}
