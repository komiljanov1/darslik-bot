from aiogram.fsm.state import State, StatesGroup


class AdminUploadStates(StatesGroup):
    choosing_subject = State()
    choosing_course = State()
    choosing_mode = State()
    choosing_existing_lesson = State()
    entering_title = State()
    entering_description = State()
    entering_order = State()
    waiting_video = State()
