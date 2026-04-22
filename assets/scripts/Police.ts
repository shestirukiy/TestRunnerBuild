import { _decorator, Component, Node, Animation } from 'cc';
import { GameManager } from './GameManager'; // <-- путь к GameManager.ts
const { ccclass, property } = _decorator;

@ccclass('Police')
export class Police extends Component {

   speedX = 300;

   @property(Animation)
   anim: Animation | null = null;
   @property(Node)
   target: Node | null = null;
   @property startDistance: number = 500;   // когда начать движение
   @property destroyDistance: number = 800; // когда удалить

   private isActive = false;
   private isDead = false;

   start() {
        if (this.anim) {
            this.anim.play('PoliceRunAnim');
        }
            
    }

   update(deltaTime: number) {
if (!GameManager.gameStarted || GameManager.isGamePaused || this.isDead) return;

    void deltaTime;
   }
}
