import { _decorator, Component, Sprite } from 'cc';

const { ccclass, property } = _decorator;

@ccclass('InvisibleInGame')
export class InvisibleInGame extends Component {

    @property({
        displayName: 'Hide Sprite',
        tooltip: 'Если включено, отключает Sprite на этой ноде и на всех дочерних',
    })
    hideSprite = true;

    onLoad() {
        this.applyVisibility();
    }

    onEnable() {
        this.applyVisibility();
    }

    private applyVisibility() {
        if (!this.hideSprite) return;

        const sprites = this.getComponentsInChildren(Sprite);
        for (const sprite of sprites) {
            if (sprite?.isValid) {
                sprite.enabled = false;
            }
        }
    }
}
