"""Workshop of local-assistant."""


class WorkshopError(Exception):
    """A problem to show to the person, in one sentence."""


class LateError(WorkshopError):
    """The time was too short: it says nothing about the quality of an answer."""


TOOLS = "install the training tools: pip install -e '.[train,convert]'"
