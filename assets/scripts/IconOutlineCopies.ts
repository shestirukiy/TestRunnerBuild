import { _decorator, Color, Component, Material, Node, Sprite, UITransform, Vec2, Vec3 } from 'cc';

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

@ccclass('IconOutlineCopies')
@requireComponent(Sprite)
@requireComponent(UITransform)
export class IconOutlineCopies extends Component {
    @property
    enabledOutline = true;

    @property
    outlineWidth = 4;

    @property(Color)
    outlineColor = new Color(0, 0, 0, 255);

    @property(Material)
    outlineMaterial: Material | null = null;

    private sourceSprite: Sprite | null = null;
    private sourceTransform: UITransform | null = null;
    private outlineRoot: Node | null = null;
    private outlineSprites: Sprite[] = [];

    onLoad() {
        this.resolveSource();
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
        if (this.outlineRoot && this.outlineRoot.isValid) {
            this.outlineRoot.destroy();
        }

        this.outlineRoot = null;
        this.outlineSprites.length = 0;
        this.sourceSprite = null;
        this.sourceTransform = null;
    }

    public refreshOutline() {
        this.syncOutline(true);
    }

    private resolveSource() {
        if (!this.sourceSprite || !this.sourceSprite.isValid) {
            this.sourceSprite = this.getComponent(Sprite);
        }

        if (!this.sourceTransform || !this.sourceTransform.isValid) {
            this.sourceTransform = this.getComponent(UITransform);
        }
    }

    private syncOutline(force: boolean) {
        this.resolveSource();

        if (!this.sourceSprite || !this.sourceTransform) {
            return;
        }

        const spriteFrame = this.sourceSprite.spriteFrame;
        const contentSize = this.sourceTransform.contentSize;
        const anchorPoint = this.sourceTransform.anchorPoint;
        const parent = this.node.parent;

        if (!this.enabledOutline || this.outlineWidth <= 0 || !spriteFrame || !parent) {
            this.setOutlineVisible(false);
            return;
        }

        const outlineRoot = this.ensureOutlineRoot(parent);
        const outlineSprites = this.ensureOutlineSprites();
        if (!outlineRoot || outlineSprites.length === 0) {
            return;
        }

        outlineRoot.active = true;
        outlineRoot.setSiblingIndex(Math.max(0, this.node.getSiblingIndex() - 1));
        outlineRoot.setPosition(this.node.position.x, this.node.position.y, this.node.position.z);
        outlineRoot.setRotationFromEuler(this.node.eulerAngles.x, this.node.eulerAngles.y, this.node.eulerAngles.z);
        outlineRoot.setScale(this.node.scale.x, this.node.scale.y, this.node.scale.z);

        const sourceSizeMode = this.sourceSprite.sizeMode;
        const sourceType = this.sourceSprite.type;
        const outlineRadius = this.outlineWidth;
        const diagonalRadius = outlineRadius * DIAGONAL_FACTOR;
        const material = this.outlineMaterial;
        if (!material) {
            this.setOutlineVisible(false);
            return;
        }
        material.setProperty('outlineColor', this.outlineColor);

        for (let i = 0; i < outlineSprites.length; i++) {
            const sprite = outlineSprites[i];
            const offset = OUTLINE_OFFSETS[i];
            const transform = sprite.getComponent(UITransform);

            sprite.node.active = true;
            sprite.spriteFrame = spriteFrame;
            sprite.type = sourceType;
            sprite.sizeMode = sourceSizeMode;
            sprite.color = new Color(255, 255, 255, 255);
            sprite.customMaterial = material;

            if (transform) {
                transform.contentSize = contentSize.clone();
                transform.anchorPoint = new Vec2(anchorPoint.x, anchorPoint.y);
            }

            const stepX = offset.x !== 0 ? (offset.y !== 0 ? diagonalRadius : outlineRadius) * offset.x : 0;
            const stepY = offset.y !== 0 ? (offset.x !== 0 ? diagonalRadius : outlineRadius) * offset.y : 0;
            sprite.node.setPosition(new Vec3(stepX, stepY, 0));
        }
    }

    private setOutlineVisible(visible: boolean) {
        if (this.outlineRoot && this.outlineRoot.isValid) {
            this.outlineRoot.active = visible;
        }
    }

    private ensureOutlineRoot(parent: Node): Node | null {
        if (!this.outlineRoot || !this.outlineRoot.isValid) {
            this.outlineRoot = parent.getChildByName('IconOutlineCopies');

            if (!this.outlineRoot) {
                this.outlineRoot = new Node('IconOutlineCopies');
                this.outlineRoot.setParent(parent);
            }
        } else if (this.outlineRoot.parent !== parent) {
            this.outlineRoot.setParent(parent);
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
