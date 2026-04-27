import { _decorator, Color, Component, Node, Sprite, UITransform, Vec3 } from 'cc';

const { ccclass, property, requireComponent } = _decorator;

@ccclass('IconOutline')
@requireComponent(Sprite)
export class IconOutline extends Component {
    @property
    enabledOutline = true;

    @property
    outlineWidth = 4;

    @property(Color)
    outlineColor = new Color(0, 0, 0, 255);

    private sourceSprite: Sprite | null = null;
    private outlineNode: Node | null = null;
    private outlineSprite: Sprite | null = null;

    onLoad() {
        this.sourceSprite = this.getComponent(Sprite);
        this.refreshOutline();
    }

    onEnable() {
        this.refreshOutline();
    }

    onValidate() {
        this.refreshOutline();
    }

    onDestroy() {
        this.outlineSprite = null;
        this.outlineNode = null;
        this.sourceSprite = null;
    }

    public refreshOutline() {
        if (!this.sourceSprite) {
            this.sourceSprite = this.getComponent(Sprite);
        }

        if (!this.sourceSprite) {
            return;
        }

        const spriteFrame = this.sourceSprite.spriteFrame;
        if (!this.enabledOutline || this.outlineWidth <= 0 || !spriteFrame) {
            if (this.outlineNode) {
                this.outlineNode.active = false;
            }
            return;
        }

        const outlineSprite = this.ensureOutlineSprite();
        if (!outlineSprite) {
            return;
        }

        const spriteFrameAny = spriteFrame as any;
        const sizeModeAny = Sprite as any;
        if (sizeModeAny?.SizeMode?.RAW !== undefined && outlineSprite.sizeMode !== sizeModeAny.SizeMode.RAW) {
            outlineSprite.sizeMode = sizeModeAny.SizeMode.RAW;
        }

        outlineSprite.node.active = true;
        outlineSprite.spriteFrame = spriteFrame;
        outlineSprite.color = this.outlineColor;

        const sourceTransform = this.node.getComponent(UITransform);
        if (sourceTransform) {
            const outlineTransform = outlineSprite.getComponent(UITransform);
            if (outlineTransform) {
                const originalSize = spriteFrameAny?.originalSize ?? sourceTransform.contentSize;
                outlineTransform.contentSize = originalSize;
                outlineTransform.anchorPoint = sourceTransform.anchorPoint;
            }

            const size = spriteFrameAny?.originalSize ?? sourceTransform.contentSize;
            const baseSize = Math.max(size.width, size.height);
            const scale = baseSize > 0 ? 1 + (this.outlineWidth * 2) / baseSize : 1;
            outlineSprite.node.setScale(new Vec3(scale, scale, 1));
        } else {
            outlineSprite.node.setScale(new Vec3(1, 1, 1));
        }
    }

    private ensureOutlineSprite(): Sprite | null {
        if (!this.outlineNode || !this.outlineNode.isValid) {
            this.outlineNode = this.node.getChildByName('IconOutline');

            if (!this.outlineNode) {
                this.outlineNode = new Node('IconOutline');
                this.outlineNode.setParent(this.node);
                this.outlineNode.setSiblingIndex(0);
            }
        }

        if (!this.outlineSprite || !this.outlineSprite.isValid) {
            this.outlineSprite = this.outlineNode.getComponent(Sprite);

            if (!this.outlineSprite) {
                this.outlineSprite = this.outlineNode.addComponent(Sprite);
            }
        }

        if (this.outlineNode && !this.outlineNode.getComponent(UITransform)) {
            this.outlineNode.addComponent(UITransform);
        }

        return this.outlineSprite;
    }
}
