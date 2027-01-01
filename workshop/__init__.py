"""Workshop of local-assistant."""


class WorkshopError(Exception):
    """A problem to show to the person, in one sentence."""


TOOLS = "install the training tools: pip install -e '.[train,convert]'"
