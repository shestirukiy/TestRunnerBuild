import { _decorator, Component, Label } from 'cc';
import type { InventoryCellDisplay } from './InventoryTypes';

const { ccclass, property } = _decorator;

@ccclass('InventoryCell')
export class InventoryCell extends Component {
    @property({
        type: Label,
        displayName: 'Value Label',
        tooltip: 'Лейбл цены предмета в этой ячейке',
    })
    valueLabel: Label | null = null;

    onLoad() {
        this.resolveReferences();
        this.clearValue();
    }

    public setEntry(entry: InventoryCellDisplay | null) {
        this.resolveReferences();

        const label = this.valueLabel;
        if (!label?.isValid) {
            return;
        }

        if (!entry) {
            this.clearValue();
            return;
        }

        label.node.active = true;
        label.string = entry.count > 1
            ? `${entry.price * entry.count}₽`
            : `${entry.price}₽`;
    }

    public clearValue() {
        const label = this.valueLabel;
        if (!label?.isValid) {
            return;
        }

        label.string = '';
        label.node.active = false;
    }

    private resolveReferences() {
        if (this.valueLabel?.isValid) {
            return;
        }

        const valueNode = this.node.getChildByName('Value');
        this.valueLabel = valueNode?.getComponent(Label) ?? valueNode?.getComponentInChildren(Label) ?? null;
    }
}
