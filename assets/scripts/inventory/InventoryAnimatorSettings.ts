import { _decorator, CCFloat } from 'cc';

const { ccclass, property } = _decorator;

@ccclass('InventoryAnimatorSettings')
export class InventoryAnimatorSettings {
    @property({
        type: CCFloat,
        displayName: 'Fly In Duration',
        tooltip: 'Сколько секунд предмет летит к целевой ячейке или к точке переполнения',
    })
    flyInDuration = 0.25;

    @property({
        type: CCFloat,
        displayName: 'Fly In End Scale',
        tooltip: 'Масштаб предмета в конце полёта в инвентарь',
    })
    flyInEndScale = 0.1;

    @property({
        type: CCFloat,
        displayName: 'Fly In Spin Turns',
        tooltip: 'Сколько полных оборотов делает предмет при полёте',
    })
    flyInSpinTurns = 2;

    @property({
        type: CCFloat,
        displayName: 'Shift Duration',
        tooltip: 'Длительность сдвига предметов при переполнении и раздвижения при группировке',
    })
    shiftDuration = 0.22;

    @property({
        type: CCFloat,
        displayName: 'Grouping Arc Duration',
        tooltip: 'Длительность полёта к копиям по параболе через низ',
    })
    groupingArcDuration = 0.35;

    @property({
        type: CCFloat,
        displayName: 'Grouping Arc Height',
        tooltip: 'Высота дуги группировки. 0 — автоматически от расстояния между ячейками',
    })
    groupingArcHeight = 0;

    @property({
        type: CCFloat,
        displayName: 'Overflow Drop Distance',
        tooltip: 'На сколько вниз падает случайный предмет при переполнении',
    })
    overflowDropDistance = 700;

    @property({
        type: CCFloat,
        displayName: 'Overflow Drop Duration',
        tooltip: 'Длительность анимации выпадения предмета',
    })
    overflowDropDuration = 0.35;

    @property({
        type: CCFloat,
        displayName: 'Squeeze Press Duration',
        tooltip: 'Длительность фазы «сжатия» перед сдвигом при переполнении',
    })
    squeezePressDuration = 0.1;

    @property({
        type: CCFloat,
        displayName: 'Squeeze Release Duration',
        tooltip: 'Длительность возврата после сжатия',
    })
    squeezeReleaseDuration = 0.08;

    @property({
        type: CCFloat,
        displayName: 'Squeeze Offset',
        tooltip: 'Смещение при сжатии. 0 — автоматически от расстояния между ячейками',
    })
    squeezeOffset = 0;

    @property({
        type: CCFloat,
        displayName: 'Queue Spacing Multiplier',
        tooltip: 'Множитель расстояния между предметами в очереди ожидания',
    })
    queueSpacingMultiplier = 1;

    @property({
        type: CCFloat,
        displayName: 'Queue Layout Duration',
        tooltip: 'Как быстро предметы в очереди занимают свои позиции ожидания',
    })
    queueLayoutDuration = 0.18;

    @property({
        type: CCFloat,
        displayName: 'Sale Fly Duration',
        tooltip: 'Длительность полёта предметов к скупщику',
    })
    saleFlyDuration = 0.25;
}
