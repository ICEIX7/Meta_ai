from app.planner.parser import planner_parser


def test_planner_parser():

    response = """
    {
      "goal": "Open Facebook",
      "reasoning": "User requested Facebook",
      "tasks": [
        {
          "id": 1,
          "title": "Open Browser",
          "description": "Open browser",
          "capability": "browser",
          "priority": 1,
          "actions": [
            {
              "type": "browser.open",
              "input": {
                "url": "https://facebook.com"
              }
            }
          ]
        },
        {
          "id": 2,
          "title": "Summary",
          "description": "",
          "capability": "llm",
          "depends_on": [1],
          "actions": [
          {
            "type": "llm.summary"
            }
          ]
        }
      ]
    }
    """

    plan = planner_parser.parse(response)

    assert plan.goal == "Open Facebook"

    assert len(plan.tasks) == 2

    assert plan.tasks[1].depends_on == [1]

    assert plan.tasks[0].capability == "browser"

    assert plan.tasks[0].actions[0].type == "browser.open"
