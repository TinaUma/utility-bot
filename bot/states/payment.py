"""FSM states for the payment flow."""

from aiogram.fsm.state import State, StatesGroup


class PaymentFSM(StatesGroup):
    """States for monthly meter reading input (v2: 5 meter inputs)."""
    ask_tariff_change = State()    # Ask if tariffs changed
    enter_cold = State()           # Enter cold water reading
    enter_hot = State()            # Enter hot water reading
    enter_elec_t1 = State()        # Enter electricity T1 (Пик)
    enter_elec_t2 = State()        # Enter electricity T2 (Ночь)
    enter_elec_t3 = State()        # Enter electricity T3 (Полупик)
    confirm = State()              # Show summary, ask to confirm


class TariffUpdateFSM(StatesGroup):
    """States for tariff update flow."""
    choose_service = State()       # Which service to update
    enter_price = State()          # New price
