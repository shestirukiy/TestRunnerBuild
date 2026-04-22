import { _decorator, Component, Sprite } from 'cc';

const { ccclass, property } = _decorator;

@ccclass('InvisibleInGame')
export class InvisibleInGame extends Component {

    @property({
        displayName: 'Hide Sprite',
        tooltip: 'If enabled, the Sprite on this node will be disabled at runtime'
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

        const sprite = this.getComponent(Sprite);
        if (sprite) {
            sprite.enabled = false;
        }
    }
}
