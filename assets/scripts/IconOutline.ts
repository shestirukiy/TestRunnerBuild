import { _decorator, Color, Component, Material, Node, Size, Sprite, UITransform, Vec2 } from 'cc';

const { ccclass, property, requireComponent } = _decorator;

@ccclass('IconOutline')
@requireComponent(Sprite)
@requireComponent(UITransform)
export class IconOutline extends Component {
    @property
    enabledOutline = true;

    @property
    outlineSize = 1;

    @property
    outlinePadding = 4;

    @property(Color)
    outlineColor = new Color(0, 0, 0, 255);

    @property(Material)
    outlineMaterial: Material | null = null;

    private sourceSprite: Sprite | null = null;
    private sourceTransform: UITransform | null = null;
    private outlineNode: Node | null = null;
    private outlineSprite: Sprite | null = null;
    private outlineTransform: UITransform | null = null;
    private runtimeOutlineMaterial: Material | null = null;
    private readonly neutralColor = new Color(255, 255, 255, 255);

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
        if (this.outlineNode && this.outlineNode.isValid) {
            this.outlineNode.destroy();
        }

        this.outlineNode = null;
        this.outlineSprite = null;
        this.outlineTransform = null;
        this.runtimeOutlineMaterial = null;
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

        if (!this.enabledOutline || this.outlinePadding <= 0 || !spriteFrame || !parent) {
            this.setOutlineVisible(false);
            return;
        }

        const outlineNode = this.ensureOutlineNode(parent);
        const outlineSprite = this.ensureOutlineSprite();
        const outlineTransform = this.outlineTransform;

        if (!outlineNode || !outlineSprite || !outlineTransform) {
            return;
        }

        const expandedWidth = Math.max(0, contentSize.width + this.outlinePadding * 2);
        const expandedHeight = Math.max(0, contentSize.height + this.outlinePadding * 2);
        const offsetX = this.outlinePadding * (2 * anchorPoint.x - 1);
        const offsetY = this.outlinePadding * (2 * anchorPoint.y - 1);
        const texture = spriteFrame.texture;
        const material = this.outlineMaterial ?? this.ensureRuntimeOutlineMaterial();

        outlineNode.active = true;
        outlineNode.setSiblingIndex(Math.max(0, this.node.getSiblingIndex() - 1));
        outlineNode.setPosition(
            this.node.position.x + offsetX,
            this.node.position.y + offsetY,
            this.node.position.z,
        );
        outlineNode.setRotationFromEuler(this.node.eulerAngles.x, this.node.eulerAngles.y, this.node.eulerAngles.z);
        outlineNode.setScale(this.node.scale.x, this.node.scale.y, this.node.scale.z);

        outlineTransform.contentSize = new Size(expandedWidth, expandedHeight);
        outlineTransform.anchorPoint = new Vec2(anchorPoint.x, anchorPoint.y);

        outlineSprite.spriteFrame = spriteFrame;
        outlineSprite.type = this.sourceSprite.type;
        outlineSprite.sizeMode = Sprite.SizeMode.CUSTOM;
        outlineSprite.color = this.neutralColor;
        outlineSprite.customMaterial = material;
        material.setProperty('outlineColor', this.outlineColor);
        material.setProperty('outlineSize', this.outlineSize);
        material.setProperty('alphaCutoff', 0.01);
        material.setProperty(
            'textureSize',
            new Vec2(texture?.width ?? contentSize.width, texture?.height ?? contentSize.height),
        );
    }

    private setOutlineVisible(visible: boolean) {
        if (this.outlineNode && this.outlineNode.isValid) {
            this.outlineNode.active = visible;
        }
    }

    private ensureOutlineNode(parent: Node): Node | null {
        if (!this.outlineNode || !this.outlineNode.isValid) {
            this.outlineNode = parent.getChildByName('IconOutline');

            if (!this.outlineNode) {
                this.outlineNode = new Node('IconOutline');
                this.outlineNode.setParent(parent);
            }
        } else if (this.outlineNode.parent !== parent) {
            this.outlineNode.setParent(parent);
        }

        if (this.outlineNode) {
            const transform = this.outlineNode.getComponent(UITransform) ?? this.outlineNode.addComponent(UITransform);
            this.outlineTransform = transform;
        }

        return this.outlineNode;
    }

    private ensureOutlineSprite(): Sprite | null {
        if (!this.outlineNode) {
            return null;
        }

        if (!this.outlineSprite || !this.outlineSprite.isValid || this.outlineSprite.node !== this.outlineNode) {
            this.outlineSprite = this.outlineNode.getComponent(Sprite) ?? this.outlineNode.addComponent(Sprite);
        }

        return this.outlineSprite;
    }

    private ensureRuntimeOutlineMaterial(): Material {
        if (!this.runtimeOutlineMaterial) {
            this.runtimeOutlineMaterial = new Material();
            this.runtimeOutlineMaterial.initialize({ effectName: 'outline-sprite-v5' });
        }

        return this.runtimeOutlineMaterial;
    }
}
