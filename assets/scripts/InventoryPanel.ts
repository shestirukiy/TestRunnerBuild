import { _decorator, Component, Node, Vec3, Prefab, instantiate, find, CCFloat, CCInteger } from 'cc';
const { ccclass, property } = _decorator;

@ccclass('InventoryPanel')
export class InventoryPanel extends Component {
    @property(Prefab)
    cellPrefab: Prefab | null = null;

    @property(Node)
    cellContainer: Node | null = null;

    @property({
        type: CCInteger,
        displayName: 'Cell Count',
        tooltip: 'Количество ячеек в инвентаре'
    })
    cellCount = 8;

    @property({
        type: CCFloat,
        displayName: 'Cell Spacing',
        tooltip: 'Расстояние между ячейками по X'
    })
    cellSpacing = 64;

    @property({
        type: CCFloat,
        displayName: 'Cell Start X',
        tooltip: 'Стартовое смещение ячеек по X'
    })
    cellStartX = 0;

    @property({
        type: CCFloat,
        displayName: 'Cell Start Y',
        tooltip: 'Стартовое смещение ячеек по Y'
    })
    cellStartY = 0;

    private spawnedCells: Node[] = [];

    start() {
        this.buildCells();
    }

    public initialize(count?: number) {
        if (count !== undefined) {
            this.cellCount = Math.max(0, Math.floor(count));
        }
        this.buildCells();
    }

    public setCount(count: number) {
        this.cellCount = Math.max(0, Math.floor(count));
        this.buildCells();
    }

    public clearCells() {
        for (const cell of this.spawnedCells) {
            if (cell && cell.isValid) {
                cell.destroy();
            }
        }
        this.spawnedCells.length = 0;
    }

    private resolveCellContainer(): Node | null {
        return this.cellContainer
            || this.node.getChildByName('Cells')
            || find('Canvas/InventoryPanel/Cells')
            || find('Canvas/Cells')
            || find('InventoryPanel/Cells')
            || find('Cells');
    }

    private buildCells() {
        const container = this.resolveCellContainer();
        if (!container) return;

        for (const child of container.children.slice()) {
            child.destroy();
        }
        this.spawnedCells.length = 0;

        if (!this.cellPrefab) return;

        const count = Math.max(0, Math.floor(this.cellCount));
        for (let i = 0; i < count; i++) {
            const cell = instantiate(this.cellPrefab);
            cell.setParent(container);
            cell.setPosition(new Vec3(this.cellStartX + i * this.cellSpacing, this.cellStartY, 0));
            this.spawnedCells.push(cell);
        }
    }
}
