import { _decorator, Color, Component, Node, Sprite, UITransform, Vec3 } from 'cc';

const { ccclass, property, requireComponent } = _decorator;

type OutlineOffset = {
    x: number;
    y: number;
};

const OUTLINE_OFFSETS: OutlineOffset[] = [
    { x: 1, y: 0 },
    { x: -1, y: 0 },
    { x: 0, y: 1 },
    { x: 0, y: -1 },
    { x: 1, y: 1 },
    { x: 1, y: -1 },
    { x: -1, y: 1 },
    { x: -1, y: -1 },
];

const DIAGONAL_FACTOR = Math.SQRT1_2;

@ccclass('IconOutline')
@requireComponent(Sprite)
@requireComponent(UITransform)
export class IconOutline extends Component {
    @property
    enabledOutline = true;

    @property
    outlineWidth = 4;

    @property(Color)
    outlineColor = new Color(0, 0, 0, 255);

    private sourceSprite: Sprite | null = null;
    private outlineRoot: Node | null = null;
    private outlineSprites: Sprite[] = [];

    private lastSpriteFrame: Sprite['spriteFrame'] | null = null;
    private lastOutlineWidth = -1;
    private lastOutlineEnabled = false;
    private lastOutlineColor = new Color(-1, -1, -1, -1);
    private lastContentWidth = -1;
    private lastContentHeight = -1;
    private lastAnchorX = -1;
    private lastAnchorY = -1;

    onLoad() {
        this.sourceSprite = this.getComponent(Sprite);
        this.syncOutline(true);
    }

    onEnable() {
        this.syncOutline(true);
    }

    onValidate() {
        this.syncOutline(true);
    }

    lateUpdate() {
        this.syncOutline(false);
    }

    onDestroy() {
        this.outlineSprites.length = 0;
        this.outlineRoot = null;
        this.sourceSprite = null;
    }

    public refreshOutline() {
        this.syncOutline(true);
    }

    private syncOutline(force: boolean) {
        if (!this.sourceSprite) {
            this.sourceSprite = this.getComponent(Sprite);
        }

        if (!this.sourceSprite) {
            return;
        }

        const sourceTransform = this.getComponent(UITransform);
        const spriteFrame = this.sourceSprite.spriteFrame;
        const contentSize = sourceTransform?.contentSize;
        const anchorPoint = sourceTransform?.anchorPoint;

        const colorChanged = this.lastOutlineColor.r !== this.outlineColor.r
            || this.lastOutlineColor.g !== this.outlineColor.g
            || this.lastOutlineColor.b !== this.outlineColor.b
            || this.lastOutlineColor.a !== this.outlineColor.a;

        const sizeChanged = !!contentSize && (
            this.lastContentWidth !== contentSize.width ||
            this.lastContentHeight !== contentSize.height
        );

        const anchorChanged = !!anchorPoint && (
            this.lastAnchorX !== anchorPoint.x ||
            this.lastAnchorY !== anchorPoint.y
        );

        const stateChanged = force
            || this.lastSpriteFrame !== spriteFrame
            || this.lastOutlineWidth !== this.outlineWidth
            || this.lastOutlineEnabled !== this.enabledOutline
            || colorChanged
            || sizeChanged
            || anchorChanged;

        if (!stateChanged) {
            return;
        }

        this.lastSpriteFrame = spriteFrame;
        this.lastOutlineWidth = this.outlineWidth;
        this.lastOutlineEnabled = this.enabledOutline;
        this.lastOutlineColor.set(this.outlineColor);

        if (contentSize) {
            this.lastContentWidth = contentSize.width;
            this.lastContentHeight = contentSize.height;
        }

        if (anchorPoint) {
            this.lastAnchorX = anchorPoint.x;
            this.lastAnchorY = anchorPoint.y;
        }

        if (!this.enabledOutline || this.outlineWidth <= 0 || !spriteFrame) {
            if (this.outlineRoot) {
                this.outlineRoot.active = false;
            }
            return;
        }

        const outlineRoot = this.ensureOutlineRoot();
        if (!outlineRoot) {
            return;
        }

        outlineRoot.active = true;
        outlineRoot.setSiblingIndex(0);

        const outlineSprites = this.ensureOutlineSprites();
        if (outlineSprites.length === 0) {
            return;
        }

        const sourceSizeMode = this.sourceSprite.sizeMode;
        const sourceType = this.sourceSprite.type;
        const outlineRadius = this.outlineWidth;
        const diagonalRadius = outlineRadius * DIAGONAL_FACTOR;

        for (let i = 0; i < outlineSprites.length; i++) {
            const sprite = outlineSprites[i];
            const offset = OUTLINE_OFFSETS[i];
            const transform = sprite.getComponent(UITransform);

            sprite.node.active = true;
            sprite.spriteFrame = spriteFrame;
            sprite.type = sourceType;
            sprite.sizeMode = sourceSizeMode;
            sprite.color = this.outlineColor;

            if (transform && contentSize) {
                transform.contentSize = contentSize;
                transform.anchorPoint = anchorPoint ?? transform.anchorPoint;
            }

            const offsetX = offset.x !== 0 ? (offset.y !== 0 ? diagonalRadius : outlineRadius) * offset.x : 0;
            const offsetY = offset.y !== 0 ? (offset.x !== 0 ? diagonalRadius : outlineRadius) * offset.y : 0;
            sprite.node.setPosition(new Vec3(offsetX, offsetY, 0));
        }

        if (sourceTransform) {
            const outlineRootTransform = outlineRoot.getComponent(UITransform);
            if (outlineRootTransform && contentSize) {
                outlineRootTransform.contentSize = contentSize;
                outlineRootTransform.anchorPoint = anchorPoint ?? outlineRootTransform.anchorPoint;
            }
        }
    }

    private ensureOutlineRoot(): Node | null {
        if (!this.outlineRoot || !this.outlineRoot.isValid) {
            this.outlineRoot = this.node.getChildByName('IconOutline');

            if (!this.outlineRoot) {
                this.outlineRoot = new Node('IconOutline');
                this.outlineRoot.setParent(this.node);
                this.outlineRoot.setSiblingIndex(0);
            }
        }

        if (this.outlineRoot && !this.outlineRoot.getComponent(UITransform)) {
            this.outlineRoot.addComponent(UITransform);
        }

        return this.outlineRoot;
    }

    private ensureOutlineSprites(): Sprite[] {
        const root = this.outlineRoot;
        if (!root) {
            return [];
        }

        if (this.outlineSprites.length === OUTLINE_OFFSETS.length && this.outlineSprites.every((sprite) => sprite && sprite.isValid)) {
            return this.outlineSprites;
        }

        this.outlineSprites.length = 0;

        for (let i = 0; i < OUTLINE_OFFSETS.length; i++) {
            const childName = `Outline_${i}`;
            let child = root.getChildByName(childName);
            if (!child) {
                child = new Node(childName);
                child.setParent(root);
            }

            if (!child.getComponent(UITransform)) {
                child.addComponent(UITransform);
            }

            let sprite = child.getComponent(Sprite);
            if (!sprite) {
                sprite = child.addComponent(Sprite);
            }

            this.outlineSprites.push(sprite);
        }

        return this.outlineSprites;
    }
}
