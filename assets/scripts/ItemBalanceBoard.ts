import {
    _decorator,
    assetManager,
    Button,
    Color,
    Component,
    Enum,
    EventMouse,
    Graphics,
    Input,
    Label,
    Layout,
    Mask,
    Node,
    Sprite,
    SpriteFrame,
    TextAsset,
    UITransform,
    Widget,
    input,
} from 'cc';
import {
    ITEM_CATEGORIES,
    ITEM_VALUES,
    ItemDatabase,
    type ItemRecord,
} from './ItemDatabase';

const { ccclass, executeInEditMode, property } = _decorator;

enum BalanceGroupMode {
    Flat = 0,
    ByValue = 1,
    ByCategory = 2,
}

const GROUP_MODE_LABELS: Record<BalanceGroupMode, string> = {
    [BalanceGroupMode.Flat]: 'Плоско',
    [BalanceGroupMode.ByValue]: 'По ценности',
    [BalanceGroupMode.ByCategory]: 'По категории',
};

const ROW_HEIGHT = 52;
const HEADER_HEIGHT = 36;
const ICON_SIZE = 40;
const UI_LAYER = 33554432;
const VIEW_HEIGHT = 780;

@ccclass('ItemBalanceBoard')
@executeInEditMode(true)
export class ItemBalanceBoard extends Component {
    @property({ type: TextAsset, displayName: 'Item Database CSV' })
    itemDatabaseCsv: TextAsset | null = null;

    @property({
        displayName: 'Use CSV Override',
        tooltip: 'Если выключено — таблица берёт данные из кода (ItemDatabase). CSV в Preview часто кэшируется и показывает старое.',
    })
    useCsvOverride = false;

    @property({
        type: Enum(BalanceGroupMode),
        displayName: 'Group Mode',
        tooltip: 'Стартовая группировка таблицы',
    })
    groupMode = BalanceGroupMode.ByValue;

    private panel: Node | null = null;
    private listHost: Node | null = null;
    private content: Node | null = null;
    private summaryLabel: Label | null = null;
    private modeLabel: Label | null = null;
    private statusLabel: Label | null = null;
    private contentTopY = VIEW_HEIGHT * 0.5;
    private built = false;

    onLoad() {
        this.refreshBoard();
        this.bindWheelListeners();
    }

    onEnable() {
        this.refreshBoard();
        this.bindWheelListeners();
    }

    onDisable() {
        this.unbindWheelListeners();
    }

    onDestroy() {
        this.unbindWheelListeners();
    }

    public setGroupMode(mode: BalanceGroupMode) {
        this.groupMode = mode;
        this.refreshBoard();
    }

    public refreshBoard() {
        try {
            this.reloadDatabase();
            this.built = false;
            this.panel = null;
            this.listHost = null;
            this.content = null;
            this.ensureUi();
            this.rebuild();
            this.bindWheelListeners();

            const checks = [
                ItemDatabase.getById('Layer37'),
                ItemDatabase.getById('Brandy'),
                ItemDatabase.getById('ButterflyKnife'),
                ItemDatabase.getById('LMCigarettes'),
            ].filter(Boolean) as ReturnType<typeof ItemDatabase.getById>[];
            const sampleText = checks
                .map((item) => `${item!.displayName}/${item!.category}/${item!.value}/₽${item!.price}`)
                .join(' · ');
            this.setStatus(`OK · ${ItemDatabase.getByKind('item').length} · ${sampleText}`);
        } catch (error) {
            console.error('[ItemBalanceBoard] Failed to build:', error);
            this.setStatus(`ERROR: ${String(error)}`);
        }
    }

    private reloadDatabase() {
        ItemDatabase.resetToDefaults();

        if (!this.useCsvOverride) {
            return;
        }

        const csvText = this.itemDatabaseCsv?.text?.trim();
        if (csvText) {
            ItemDatabase.registerRecordsFromCsv(csvText);
        }
    }

    private setStatus(text: string) {
        if (this.statusLabel) {
            this.statusLabel.string = text;
        }
    }

    private bindWheelListeners() {
        this.unbindWheelListeners();
        input.on(Input.EventType.MOUSE_WHEEL, this.onMouseWheel, this);
        this.node.on(Node.EventType.MOUSE_WHEEL, this.onMouseWheel, this);
        this.panel?.on(Node.EventType.MOUSE_WHEEL, this.onMouseWheel, this);
        this.listHost?.on(Node.EventType.MOUSE_WHEEL, this.onMouseWheel, this);
    }

    private unbindWheelListeners() {
        input.off(Input.EventType.MOUSE_WHEEL, this.onMouseWheel, this);
        this.node.off(Node.EventType.MOUSE_WHEEL, this.onMouseWheel, this);
        this.panel?.off(Node.EventType.MOUSE_WHEEL, this.onMouseWheel, this);
        this.listHost?.off(Node.EventType.MOUSE_WHEEL, this.onMouseWheel, this);
    }

    private onMouseWheel(event: EventMouse) {
        if (!this.content?.isValid) {
            return;
        }

        // В Cocos getScrollY() > 0 обычно = колесо вверх.
        // Колесо вниз должно показывать предметы ниже → content.y растёт.
        const raw = event.getScrollY();
        if (raw === 0) {
            return;
        }

        const step = Math.max(56, Math.min(180, Math.abs(raw) * 0.45));
        this.scrollContentBy(raw > 0 ? -step : step);
        event.propagationStopped = true;
    }

    private scrollContentBy(deltaY: number) {
        if (!this.content?.isValid) {
            return;
        }

        const contentTransform = this.content.getComponent(UITransform);
        const contentHeight = contentTransform?.contentSize.height ?? 0;
        const minY = this.contentTopY;
        const maxY = Math.max(minY, minY + Math.max(0, contentHeight - VIEW_HEIGHT));
        const nextY = Math.min(maxY, Math.max(minY, this.content.position.y + deltaY));
        this.content.setPosition(this.content.position.x, nextY, 0);
    }

    private ensureUi() {
        if (this.built && this.panel?.isValid && this.content?.isValid) {
            return;
        }

        this.built = true;
        this.node.layer = UI_LAYER;

        const oldPanel = this.node.getChildByName('BalancePanel');
        if (oldPanel?.isValid) {
            oldPanel.destroy();
        }

        const panel = new Node('BalancePanel');
        panel.layer = UI_LAYER;
        panel.setParent(this.node);
        panel.setPosition(0, 0, 0);
        this.ensureTransform(panel, 2200, 1000);
        const widget = panel.addComponent(Widget);
        widget.isAlignTop = true;
        widget.isAlignBottom = true;
        widget.isAlignLeft = true;
        widget.isAlignRight = true;
        widget.top = 20;
        widget.bottom = 20;
        widget.left = 40;
        widget.right = 40;
        widget.alignMode = Widget.AlignMode.ALWAYS;
        this.fillBackground(panel, new Color(28, 30, 36, 255));
        this.panel = panel;

        const title = this.createLabel(panel, 'Item Balance', 34, new Color(240, 240, 240, 255));
        title.node.setPosition(0, 450, 0);

        this.statusLabel = this.createLabel(panel, 'loading...', 16, new Color(120, 220, 140, 255)).getComponent(Label);
        this.statusLabel!.node.setPosition(700, 450, 0);

        this.modeLabel = this.createLabel(panel, '', 20, new Color(200, 210, 255, 255)).getComponent(Label);
        this.modeLabel!.node.setPosition(-700, 400, 0);

        this.summaryLabel = this.createLabel(panel, '', 15, new Color(180, 180, 180, 255)).getComponent(Label);
        this.summaryLabel!.node.setPosition(0, 360, 0);
        this.summaryLabel!.overflow = Label.Overflow.RESIZE_HEIGHT;
        this.ensureTransform(this.summaryLabel!.node, 2000, 50);

        this.createModeButton(panel, 'Плоско', BalanceGroupMode.Flat, -900, 400);
        this.createModeButton(panel, 'По ценности', BalanceGroupMode.ByValue, -700, 400);
        this.createModeButton(panel, 'По категории', BalanceGroupMode.ByCategory, -470, 400);
        this.createModeButton(panel, 'Обновить', null, 700, 400, () => this.refreshBoard());
        this.createModeButton(panel, '▲', null, 900, 400, () => this.scrollContentBy(120));
        this.createModeButton(panel, '▼', null, 1000, 400, () => this.scrollContentBy(-120));

        const listHost = new Node('ListHost');
        listHost.layer = UI_LAYER;
        listHost.setParent(panel);
        listHost.setPosition(0, -40, 0);
        this.ensureTransform(listHost, 2100, VIEW_HEIGHT);
        this.fillBackground(listHost, new Color(22, 24, 30, 255));
        listHost.addComponent(Mask);
        this.listHost = listHost;

        const content = new Node('Content');
        content.layer = UI_LAYER;
        content.setParent(listHost);
        this.ensureTransform(content, 2050, 200);
        content.getComponent(UITransform)!.setAnchorPoint(0.5, 1);
        this.contentTopY = VIEW_HEIGHT * 0.5;
        content.setPosition(0, this.contentTopY, 0);

        const layout = content.addComponent(Layout);
        layout.type = Layout.Type.VERTICAL;
        layout.resizeMode = Layout.ResizeMode.CONTAINER;
        layout.spacingY = 3;
        layout.paddingTop = 6;
        layout.paddingBottom = 20;
        layout.verticalDirection = Layout.VerticalDirection.TOP_TO_BOTTOM;

        this.content = content;
        this.bindWheelListeners();
    }

    private createModeButton(
        parent: Node,
        text: string,
        mode: BalanceGroupMode | null,
        x: number,
        y: number,
        onClick?: () => void,
    ) {
        const buttonNode = new Node(`Btn_${text}`);
        buttonNode.layer = UI_LAYER;
        buttonNode.setParent(parent);
        buttonNode.setPosition(x, y, 0);
        this.ensureTransform(buttonNode, text.length <= 2 ? 70 : 180, 40);
        this.fillBackground(buttonNode, new Color(55, 62, 78, 255));

        this.createLabel(buttonNode, text, 17, Color.WHITE);

        buttonNode.addComponent(Button).transition = Button.Transition.NONE;
        buttonNode.on(Button.EventType.CLICK, () => {
            if (onClick) {
                onClick();
                return;
            }

            if (mode !== null) {
                this.setGroupMode(mode);
            }
        });
    }

    private rebuild() {
        if (!this.content?.isValid) {
            return;
        }

        for (const child of this.content.children.slice()) {
            child.destroy();
        }

        const items = ItemDatabase.getByKind('item')
            .slice()
            .sort((left, right) => left.id.localeCompare(right.id));

        if (this.modeLabel) {
            this.modeLabel.string = `Группировка: ${GROUP_MODE_LABELS[this.groupMode]}`;
        }

        if (this.summaryLabel) {
            this.summaryLabel.string = this.buildSummary(items);
        }

        const sections = this.buildSections(items);
        for (const section of sections) {
            this.content.addChild(this.createHeaderRow(`${section.title}  (${section.items.length})`));
            for (const item of section.items) {
                this.content.addChild(this.createItemRow(item));
            }
        }

        this.content.getComponent(Layout)?.updateLayout();
        this.content.setPosition(0, this.contentTopY, 0);
    }

    private buildSections(items: ItemRecord[]) {
        if (this.groupMode === BalanceGroupMode.Flat) {
            return [{ title: 'Все предметы', items }];
        }

        if (this.groupMode === BalanceGroupMode.ByValue) {
            return ITEM_VALUES.map((value) => ({
                title: `value: ${value}`,
                items: items
                    .filter((item) => item.value === value)
                    .sort((a, b) => a.category.localeCompare(b.category) || a.price - b.price),
            }));
        }

        return ITEM_CATEGORIES.map((category) => ({
            title: `category: ${category}`,
            items: items
                .filter((item) => item.category === category)
                .sort((a, b) => ITEM_VALUES.indexOf(a.value) - ITEM_VALUES.indexOf(b.value) || a.price - b.price),
        }));
    }

    private buildSummary(items: ItemRecord[]) {
        const byValue = ITEM_VALUES
            .map((value) => `${value}:${items.filter((item) => item.value === value).length}`)
            .join('  ');
        const byCategory = ITEM_CATEGORIES
            .map((category) => `${category}:${items.filter((item) => item.category === category).length}`)
            .join('  ');
        const matrixBits: string[] = [];
        for (const category of ITEM_CATEGORIES) {
            for (const value of ITEM_VALUES) {
                const count = items.filter((item) => item.category === category && item.value === value).length;
                if (count > 0) {
                    matrixBits.push(`${category}/${value}=${count}`);
                }
            }
        }

        return `Всего ${items.length}  |  ${byValue}  |  ${byCategory}  |  ${matrixBits.join(' · ')}`;
    }

    private createHeaderRow(title: string) {
        const row = new Node(`Header_${title}`);
        row.layer = UI_LAYER;
        this.ensureTransform(row, 2050, HEADER_HEIGHT);
        this.fillBackground(row, new Color(45, 52, 68, 255));
        const label = this.createLabel(row, title, 20, new Color(255, 220, 140, 255));
        label.node.setPosition(-780, 0, 0);
        label.horizontalAlign = Label.HorizontalAlign.LEFT;
        this.ensureTransform(label.node, 1400, HEADER_HEIGHT);
        return row;
    }

    private createItemRow(item: ItemRecord) {
        const row = new Node(`Row_${item.id}`);
        row.layer = UI_LAYER;
        this.ensureTransform(row, 2050, ROW_HEIGHT);
        this.fillBackground(row, new Color(38, 42, 52, 255));

        const iconNode = new Node('Icon');
        iconNode.layer = UI_LAYER;
        iconNode.setParent(row);
        iconNode.setPosition(-980, 0, 0);
        this.ensureTransform(iconNode, ICON_SIZE, ICON_SIZE);
        const sprite = iconNode.addComponent(Sprite);
        sprite.sizeMode = Sprite.SizeMode.CUSTOM;
        void this.loadIcon(sprite, item.iconUuid);

        const outlineColor = ItemDatabase.getOutlineColorByValue(item.value);
        const text = `${item.displayName}   |   ${item.category}   |   ${item.value}   |   ₽${item.price}   |   id:${item.id}`;
        const label = this.createLabel(row, text, 17, outlineColor);
        label.node.setPosition(-100, 0, 0);
        label.horizontalAlign = Label.HorizontalAlign.LEFT;
        this.ensureTransform(label.node, 1700, ROW_HEIGHT);
        return row;
    }

    private loadIcon(sprite: Sprite, iconUuid: string) {
        const uuid = iconUuid.trim();
        if (!uuid || !sprite?.isValid) {
            return;
        }

        assetManager.loadAny({ uuid, type: SpriteFrame }, (error, asset) => {
            if (error || !asset || !sprite.isValid) {
                return;
            }

            sprite.spriteFrame = asset as SpriteFrame;
        });
    }

    private createLabel(parent: Node, text: string, fontSize: number, color: Color) {
        const node = new Node('Label');
        node.layer = UI_LAYER;
        node.setParent(parent);
        this.ensureTransform(node, 400, 36);
        const label = node.addComponent(Label);
        label.string = text;
        label.fontSize = fontSize;
        label.lineHeight = fontSize + 4;
        label.color = color.clone();
        label.overflow = Label.Overflow.NONE;
        label.horizontalAlign = Label.HorizontalAlign.CENTER;
        label.verticalAlign = Label.VerticalAlign.CENTER;
        label.cacheMode = Label.CacheMode.NONE;
        label.useSystemFont = true;
        return label;
    }

    private ensureTransform(node: Node, width: number, height: number) {
        const transform = node.getComponent(UITransform) ?? node.addComponent(UITransform);
        transform.setContentSize(width, height);
        transform.setAnchorPoint(0.5, 0.5);
        return transform;
    }

    private fillBackground(node: Node, color: Color) {
        const graphics = node.getComponent(Graphics) ?? node.addComponent(Graphics);
        const transform = node.getComponent(UITransform) ?? this.ensureTransform(node, 100, 100);
        graphics.clear();
        graphics.fillColor = color;
        graphics.rect(
            -transform.contentSize.width * 0.5,
            -transform.contentSize.height * 0.5,
            transform.contentSize.width,
            transform.contentSize.height,
        );
        graphics.fill();
    }
}
