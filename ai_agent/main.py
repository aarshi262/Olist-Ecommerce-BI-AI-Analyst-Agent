from ai_agent.database import (
    get_business_metrics,
    get_seller_delivery_performance,
    get_state_delivery_performance,
    get_customer_review_analysis,
    get_delivery_review_analysis,
    get_category_revenue_analysis
)

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import requests


app = FastAPI(
    title="Olist AI Analyst Agent",
    description="AI-powered E-commerce Business Analyst",
    version="1.4.0"
)

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "llama3.2:1b"


class ChatRequest(BaseModel):
    question: str


@app.get("/")
def home():
    return {"message": "Olist AI Analyst Agent is running"}


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "model": MODEL_NAME
    }


def format_top_sellers(sellers):
    lines = []

    for index, item in enumerate(sellers, start=1):
        lines.append(
            f"{index}. Seller ID: {item['seller_id']} | "
            f"Orders: {item['total_orders']} | "
            f"Late Orders: {item['late_orders']} | "
            f"Late Rate: {item['late_delivery_percentage']}%"
        )

    return "\n".join(lines)


def format_top_states(states):
    lines = []

    for index, item in enumerate(states, start=1):
        lines.append(
            f"{index}. Seller State: {item['seller_state']} | "
            f"Orders: {item['total_orders']:,} | "
            f"Late Orders: {item['late_orders']:,} | "
            f"Late Rate: {item['late_delivery_percentage']}%"
        )

    return "\n".join(lines)


@app.post("/chat")
def chat(request: ChatRequest):

    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    try:
        metrics = get_business_metrics()
        seller_performance = get_seller_delivery_performance()
        state_performance = get_state_delivery_performance()
        customer_reviews = get_customer_review_analysis()
        delivery_reviews = get_delivery_review_analysis()
        category_revenue = get_category_revenue_analysis()

        if "total_orders" not in metrics:
            raise ValueError(
                "total_orders is missing from get_business_metrics()."
            )

    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail=f"Database connection failed: {error}"
        )
    delivery_review_summary = {}

    for item in delivery_reviews:
        delivery_review_summary[item["delivery_status"]] = {
            "total_reviews": item["total_reviews"],
            "average_review_score": item["average_review_score"],
            "low_rated_reviews": item["low_rated_reviews"],
            "low_rating_percentage": item["low_rating_percentage"]
        }

    late_review = delivery_review_summary.get("Late Delivery", {})
    ontime_review = delivery_review_summary.get("On-Time Delivery", {})

    late_delivery_percentage = round(
        (
            metrics["late_orders"] /
            metrics["total_delivered_orders"]
        ) * 100,
        2
    ) if metrics["total_delivered_orders"] else 0

    ontime_delivery_percentage = round(
        100 - late_delivery_percentage,
        2
    )

    total_reviews = customer_reviews["total_reviews"]

    for item in customer_reviews["review_score_distribution"]:
        item["percentage"] = round(
            (item["total_reviews"] / total_reviews) * 100,
            2
        ) if total_reviews else 0

    top_5_sellers = sorted(
        seller_performance,
        key=lambda seller: seller["late_delivery_percentage"],
        reverse=True
    )[:5]

    top_5_states = sorted(
        state_performance,
        key=lambda state: state["late_delivery_percentage"],
        reverse=True
    )[:5]

    business_insights = {}

    if seller_performance:
        business_insights["highest_late_delivery_seller"] = max(
            seller_performance,
            key=lambda seller: seller["late_delivery_percentage"]
        )

    if state_performance:
        business_insights["highest_late_delivery_state"] = max(
            state_performance,
            key=lambda state: state["late_delivery_percentage"]
        )

        business_insights["highest_order_volume_state"] = max(
            state_performance,
            key=lambda state: state["total_orders"]
        )

    seller = business_insights.get(
        "highest_late_delivery_seller", {}
    )

    late_state = business_insights.get(
        "highest_late_delivery_state", {}
    )

    volume_state = business_insights.get(
        "highest_order_volume_state", {}
    )

    recommendations = [
        (
            f"Monitor the seller with the highest observed late "
            f"delivery rate ({seller.get('seller_id', 'N/A')}). "
            "Review order fulfillment regularly and create a "
            "performance improvement plan."
        ),
        (
            f"Investigate delivery operations associated with "
            f"seller state {late_state.get('seller_state', 'N/A')}, "
            f"which has a late delivery rate of "
            f"{late_state.get('late_delivery_percentage', 'N/A')}%. "
            "Review delivery timelines and identify operational "
            "bottlenecks using order-level records."
        ),
        (
            f"Prioritize delivery capacity monitoring in seller "
            f"state {volume_state.get('seller_state', 'N/A')}, "
            f"which has {volume_state.get('total_orders', 'N/A')} "
            "orders in the analyzed data."
        ),
        (
            "Improve customer communication for delayed orders. "
            f"Late-delivery reviews have an average rating of "
            f"{late_review.get('average_review_score', 'N/A')}, "
            f"compared with "
            f"{ontime_review.get('average_review_score', 'N/A')} "
            "for on-time deliveries."
        ),
        (
            "Introduce an early-warning process that compares "
            "actual delivery progress with estimated delivery dates. "
            "Escalate orders at risk of missing their estimated "
            "delivery date."
        )
    ]

    recommendations_text = "\n".join(
        f"{i}. {item}"
        for i, item in enumerate(recommendations, start=1)
    )


    verified_findings = f"""
VERIFIED BUSINESS FINDINGS

OVERALL ORDER AND DELIVERY PERFORMANCE

Total Orders in Database: {metrics['total_orders']}
Total Delivered Orders: {metrics['total_delivered_orders']}
Late Orders: {metrics['late_orders']}
Late Delivery Percentage: {late_delivery_percentage}%
On-Time Delivery Percentage: {ontime_delivery_percentage}%
Average Delivery Days: {metrics['average_delivery_days']}

Total orders and delivered orders are different metrics.

HIGHEST LATE-DELIVERY SELLER

Seller ID: {seller.get('seller_id', 'N/A')}
Total Orders: {seller.get('total_orders', 'N/A')}
Late Orders: {seller.get('late_orders', 'N/A')}
Late Rate: {seller.get('late_delivery_percentage', 'N/A')}%

HIGHEST LATE-DELIVERY SELLER STATE

Seller State: {late_state.get('seller_state', 'N/A')}
Total Orders: {late_state.get('total_orders', 'N/A')}
Late Orders: {late_state.get('late_orders', 'N/A')}
Late Rate: {late_state.get('late_delivery_percentage', 'N/A')}%

HIGHEST ORDER-VOLUME SELLER STATE

Seller State: {volume_state.get('seller_state', 'N/A')}
Total Orders: {volume_state.get('total_orders', 'N/A')}
Late Orders: {volume_state.get('late_orders', 'N/A')}
Late Rate: {volume_state.get('late_delivery_percentage', 'N/A')}%

CUSTOMER REVIEW ANALYSIS

Total Reviews: {customer_reviews['total_reviews']}
Average Review Score: {customer_reviews['average_review_score']}
Low-Rated Reviews: {customer_reviews['low_rated_reviews']}
Low-Rating Percentage: {customer_reviews['low_rating_percentage']}%

DELIVERY-WISE CUSTOMER SATISFACTION

{delivery_review_summary}

TOP 5 SELLERS

{format_top_sellers(top_5_sellers)}

TOP 5 SELLER STATES BY LATE-DELIVERY RATE

{format_top_states(top_5_states)}

BUSINESS RECOMMENDATIONS

{recommendations_text}
"""

    q = question.lower()

    highest_words = [
        "highest",
        "maximum",
        "max",
        "top",
        "most"
    ]


    is_state_order_volume_question = (
        "state" in q
        and any(word in q for word in highest_words)
        and (
            "order" in q
            or "orders" in q
            or "order volume" in q
        )
    )

    is_total_and_delivered_question = (
        "total" in q
        and "delivered" in q
        and "order" in q
    )

    is_total_orders_question = (
        (
            "total orders" in q
            or "how many orders" in q
            or "number of orders" in q
            or "orders in the database" in q
            or "orders are there" in q
        )
        and "delivered" not in q
        and "late" not in q
        and not is_state_order_volume_question
    )

    is_delivered_orders_question = (
        (
            "delivered orders" in q
            or "how many delivered" in q
            or "number of delivered" in q
        )
        and "total" not in q
        and "late" not in q
    )

    is_state_late_question = (
        "state" in q
        and "late" in q
        and any(word in q for word in highest_words)
    )

    is_seller_late_question = (
        "seller" in q
        and "state" not in q
        and "late" in q
        and any(word in q for word in highest_words)
    )

    is_customer_satisfaction_question = (
        (
            "customer satisfaction" in q
            or "customer review" in q
            or "review" in q
            or "rating" in q
        )
        and "late" in q
        and (
            "on-time" in q
            or "on time" in q
            or "ontime" in q
        )
    )

    is_average_customer_review_question = (
        "average" in q
        and (
            "customer review" in q
            or "review score" in q
            or "average rating" in q
        )
        and "late" not in q
        and "on-time" not in q
        and "on time" not in q
    )

    is_category_revenue_question = (
        ("category" in q or "categories" in q)
        and ("revenue" in q or "sales" in q)
    )

    is_overall_business_question = (
        "overall" in q
        and (
            "business" in q
            or "performance" in q
        )
    )

    is_business_problems_question = (
        any(term in q for term in [
            "business problem",
            "business issue",
            "business challenge",
            "problems identified",
            "issues identified",
            "main problems",
            "key problems",
            "areas for improvement",
            "priorities for improvement",
            "improvement priorities"
        ])
        and not is_customer_satisfaction_question
    )

    is_late_delivery_percentage_question = (
        "late" in q
        and "delivery" in q
        and "percentage" in q
        and (
            "overall" in q
            or "total" in q
        )
    )

    is_ontime_delivery_percentage_question = (
        (
            "on-time" in q
            or "on time" in q
            or "ontime" in q
        )
        and "delivery" in q
        and "percentage" in q
    )

    is_average_delivery_question = (
        "average delivery time" in q
        or "average delivery days" in q
        or (
            "12.56" in q
            and "delivery" in q
        )
    )

    is_business_performance_question = (
        any(term in q for term in [
            "business performance",
            "factors affecting",
            "main factors",
            "improvements would you recommend",
            "improve business performance",
            "business improvement"
        ])
        and not is_business_problems_question
    )

    response_source = "database"

    if is_state_order_volume_question and volume_state:

        response_source = "database"

        top_5_order_volume_states = sorted(
            state_performance,
            key=lambda state: state["total_orders"],
            reverse=True
        )[:5]

        volume_state_list = "\n".join(
            f"{i}. Seller State: {item['seller_state']} | "
            f"Orders: {item['total_orders']:,} | "
            f"Late Orders: {item['late_orders']:,} | "
            f"Late Rate: {item['late_delivery_percentage']}%"
            for i, item in enumerate(
                top_5_order_volume_states,
                start=1
            )
        )

        ai_answer = (
            "**Seller State with the Highest Number of Orders**\n\n"
            f"- Seller State: {volume_state['seller_state']}\n"
            f"- Total Orders: {volume_state['total_orders']:,}\n"
            f"- Late Orders: {volume_state['late_orders']:,}\n"
            f"- Late Delivery Rate: "
            f"{volume_state['late_delivery_percentage']}%\n\n"
            "**Top 5 Seller States by Order Volume**\n\n"
            f"{volume_state_list}"
        )

    elif is_total_and_delivered_question:
        response_source = "database"

        ai_answer = (
            "**Olist Order Summary**\n\n"
            f"- Total Orders: {metrics['total_orders']:,}\n"
            f"- Total Delivered Orders: "
            f"{metrics['total_delivered_orders']:,}"
        )

    elif is_total_orders_question:
        response_source = "database"

        ai_answer = (
            "**Total Orders in Olist Database**\n\n"
            f"The Olist database contains "
            f"{metrics['total_orders']:,} total orders."
        )

    elif is_delivered_orders_question:
        response_source = "database"

        ai_answer = (
            "**Total Delivered Orders**\n\n"
            f"The Olist database contains "
            f"{metrics['total_delivered_orders']:,} delivered orders."
        )

    elif is_late_delivery_percentage_question:

        response_source = "database"

        ai_answer = (
            "**Overall Late-Delivery Percentage**\n\n"
            f"The overall late-delivery percentage is "
            f"{late_delivery_percentage}%."
        )

    elif is_ontime_delivery_percentage_question:

        response_source = "database"

        ai_answer = (
            "**Overall On-Time Delivery Percentage**\n\n"
            f"The overall on-time delivery percentage is "
            f"{ontime_delivery_percentage}%."
        )

    elif is_state_late_question and late_state:

        response_source = "database"

        ai_answer = (
            "**Highest Late-Delivery Seller State**\n\n"
            f"- Seller State: {late_state['seller_state']}\n"
            f"- Total Orders: {late_state['total_orders']:,}\n"
            f"- Late Orders: {late_state['late_orders']:,}\n"
            f"- Late Delivery Rate: "
            f"{late_state['late_delivery_percentage']}%\n\n"
            "**Top 5 Seller States by Late-Delivery Percentage**\n\n"
            f"{format_top_states(top_5_states)}\n\n"
            "These are seller-state results, not customer-location "
            "results. The database does not establish the reasons "
            "for the delivery delays."
        )


    elif is_seller_late_question and seller:

        response_source = "database"

        ai_answer = (
            "**Highest Late-Delivery Seller**\n\n"
            f"- Seller ID: {seller['seller_id']}\n"
            f"- Total Orders: {seller['total_orders']}\n"
            f"- Late Orders: {seller['late_orders']}\n"
            f"- Late Delivery Rate: "
            f"{seller['late_delivery_percentage']}%\n\n"
            "**Top 5 Sellers by Late-Delivery Percentage**\n\n"
            f"{format_top_sellers(top_5_sellers)}\n\n"
            "These results are from the returned top 10 seller "
            "records, not necessarily every seller in the database."
        )

    elif is_average_customer_review_question:

        response_source = "database"

        ai_answer = (
            "**Average Customer Review Score**\n\n"
            f"- Average Review Score: "
            f"{customer_reviews['average_review_score']} / 5\n"
            f"- Total Reviews: "
            f"{customer_reviews['total_reviews']:,}\n\n"
            "This score represents the average customer review "
            "rating in the Olist dataset."
        )

    elif is_category_revenue_question:

        response_source = "database"

        if category_revenue:

            category_lines = []

            for index, item in enumerate(category_revenue, start=1):
                category_lines.append(
                    f"{index}. {item['category']}: "
                    f"R$ {item['total_revenue']:,.2f}"
                )

            ai_answer = (
                "**Top Product Categories by Revenue**\n\n"
                + "\n".join(category_lines)
                + "\n\nRevenue is calculated using product item prices."
            )

        else:
            ai_answer = (
                "No product category revenue data was found in the database."
            )
    elif (
        is_customer_satisfaction_question
        and late_review
        and ontime_review
    ):

        response_source = "database"

        ai_answer = (
            "**Customer Satisfaction: Late vs On-Time Deliveries**\n\n"
            "**1. Average Review Rating**\n\n"
            f"- Late Delivery: {late_review['average_review_score']} / 5\n"
            f"- On-Time Delivery: {ontime_review['average_review_score']} / 5\n\n"
            "**2. Total Reviews**\n\n"
            f"- Late Delivery: {late_review['total_reviews']:,}\n"
            f"- On-Time Delivery: {ontime_review['total_reviews']:,}\n\n"
            "**3. Low-Rated Reviews (1 or 2 Stars)**\n\n"
            f"- Late Delivery: {late_review['low_rated_reviews']:,} "
            f"({late_review['low_rating_percentage']}%)\n"
            f"- On-Time Delivery: {ontime_review['low_rated_reviews']:,} "
            f"({ontime_review['low_rating_percentage']}%)\n\n"
            "**Key Finding**\n\n"
            "Late-delivery reviews have a lower average score and "
            "a higher percentage of low ratings. This is an observed "
            "association, not proof of causation.\n\n"
            "**Five Practical Improvements**\n\n"
            f"{recommendations_text}"
        )


    elif is_average_delivery_question:

        response_source = "database"

        ai_answer = (
            "**Average Delivery Time Analysis**\n\n"
            f"- Average Delivery Time: "
            f"{metrics['average_delivery_days']} days\n"
            f"- Total Delivered Orders: "
            f"{metrics['total_delivered_orders']:,}\n"
            f"- Late Orders: {metrics['late_orders']:,}\n"
            f"- Late Delivery Rate: {late_delivery_percentage}%\n"
            f"- On-Time Delivery Rate: {ontime_delivery_percentage}%\n\n"
            "**Interpretation**\n\n"
            "Average delivery time alone does not establish whether "
            "delivery is fast or slow. A suitable benchmark is "
            "needed for comparison."
        )


    elif is_overall_business_question:

        response_source = "database"

        ai_answer = (
            "**Overall Business Performance Summary**\n\n"
            "**1. Order and Delivery Performance**\n\n"
            f"- Total Orders: {metrics['total_orders']:,}\n"
            f"- Delivered Orders: {metrics['total_delivered_orders']:,}\n"
            f"- Late Orders: {metrics['late_orders']:,}\n"
            f"- Late Delivery Rate: {late_delivery_percentage}%\n"
            f"- On-Time Delivery Rate: {ontime_delivery_percentage}%\n"
            f"- Average Delivery Time: "
            f"{metrics['average_delivery_days']} days\n\n"
            "**2. Freight Performance**\n\n"
            f"- Average Freight per Order: "
            f"R$ {metrics['average_freight_per_order']}\n\n"
            "**3. Customer Satisfaction**\n\n"
            f"- Total Reviews: {customer_reviews['total_reviews']:,}\n"
            f"- Average Review Score: "
            f"{customer_reviews['average_review_score']} / 5\n"
            f"- Low-Rated Reviews: "
            f"{customer_reviews['low_rated_reviews']:,}\n"
            f"- Low-Rating Percentage: "
            f"{customer_reviews['low_rating_percentage']}%\n\n"
            "**4. Delivery-wise Customer Satisfaction**\n\n"
            f"- Late Delivery Average Rating: "
            f"{late_review.get('average_review_score', 'N/A')} / 5\n"
            f"- On-Time Delivery Average Rating: "
            f"{ontime_review.get('average_review_score', 'N/A')} / 5\n\n"
            "**5. Five Business Recommendations**\n\n"
            f"{recommendations_text}"
        )

    elif is_business_problems_question:

        response_source = "database"

        ai_answer = (
            "**Main Business Problems Identified in the Olist Dataset**\n\n"
            "**1. Overall Late Deliveries**\n\n"
            f"- Total Orders: {metrics['total_orders']:,}\n"
            f"- Delivered Orders: {metrics['total_delivered_orders']:,}\n"
            f"- Late Orders: {metrics['late_orders']:,}\n"
            f"- Overall Late-Delivery Rate: {late_delivery_percentage}%\n\n"
            "The database identifies late deliveries as an area "
            "requiring attention. It does not establish the specific causes.\n\n"
            "**2. High Late-Delivery Rate Among Certain Sellers**\n\n"
            f"- Seller ID: {seller.get('seller_id', 'N/A')}\n"
            f"- Total Orders: {seller.get('total_orders', 'N/A')}\n"
            f"- Late Orders: {seller.get('late_orders', 'N/A')}\n"
            f"- Late-Delivery Rate: "
            f"{seller.get('late_delivery_percentage', 'N/A')}%\n\n"
            "**3. Seller-State Delivery Performance**\n\n"
            f"- Highest Late-Delivery Seller State: "
            f"{late_state.get('seller_state', 'N/A')}\n"
            f"- Late-Delivery Rate: "
            f"{late_state.get('late_delivery_percentage', 'N/A')}%\n\n"
            "**4. Customer Satisfaction for Late Deliveries**\n\n"
            f"- Late-Delivery Average Rating: "
            f"{late_review.get('average_review_score', 'N/A')} / 5\n"
            f"- On-Time Average Rating: "
            f"{ontime_review.get('average_review_score', 'N/A')} / 5\n"
            f"- Late-Delivery Low-Rating Percentage: "
            f"{late_review.get('low_rating_percentage', 'N/A')}%\n"
            f"- On-Time Low-Rating Percentage: "
            f"{ontime_review.get('low_rating_percentage', 'N/A')}%\n\n"
            "This is an association, not proof of causation.\n\n"
            "**5. High Order Volume in Seller State**\n\n"
            f"- Seller State: {volume_state.get('seller_state', 'N/A')}\n"
            f"- Total Orders: {volume_state.get('total_orders', 'N/A'):,}\n\n"
            "**Five Priorities for Improvement**\n\n"
            f"{recommendations_text}"
        )

    elif is_business_performance_question:

        response_source = "database"

        ai_answer = (
            "**Main Factors Affecting Olist's Business Performance**\n\n"
            "**1. Overall Late Deliveries**\n"
            f"- Total Orders: {metrics['total_orders']:,}\n"
            f"- Delivered Orders: {metrics['total_delivered_orders']:,}\n"
            f"- Late Orders: {metrics['late_orders']:,}\n"
            f"- Late Delivery Rate: {late_delivery_percentage}%\n"
            f"- On-Time Delivery Rate: {ontime_delivery_percentage}%\n\n"
            "**2. Seller-Level Delivery Performance**\n"
            f"- Highest observed seller late rate: "
            f"{seller.get('late_delivery_percentage', 'N/A')}%\n"
            f"- Seller ID: {seller.get('seller_id', 'N/A')}\n\n"
            "**3. Seller-State Delivery Performance**\n"
            f"- Highest late-delivery state: "
            f"{late_state.get('seller_state', 'N/A')}\n"
            f"- Late rate: "
            f"{late_state.get('late_delivery_percentage', 'N/A')}%\n\n"
            "**4. Customer Satisfaction**\n"
            f"- Overall average review score: "
            f"{customer_reviews['average_review_score']} / 5\n"
            f"- Late-delivery average rating: "
            f"{late_review.get('average_review_score', 'N/A')} / 5\n"
            f"- On-time average rating: "
            f"{ontime_review.get('average_review_score', 'N/A')} / 5\n\n"
            "**5. Average Delivery Time**\n"
            f"- Average delivery time: "
            f"{metrics['average_delivery_days']} days\n\n"
            "**Five Recommended Improvements**\n\n"
            f"{recommendations_text}"
        )

    else:

        system_prompt = f"""
You are a careful e-commerce business analyst.

Answer the user's question using ONLY the verified database
findings supplied below.

VERIFIED DATABASE FINDINGS:

{verified_findings}

CRITICAL FACTUAL RULES:

1. Total orders: {metrics['total_orders']}.
2. Delivered orders: {metrics['total_delivered_orders']}.
3. These are different metrics. Never confuse them.
4. Late-delivery rate: {late_delivery_percentage}%.
5. On-time delivery rate: {ontime_delivery_percentage}%.
6. Average delivery time: {metrics['average_delivery_days']} days.
7. Average delivery time alone does not prove whether delivery
   is fast or slow.
8. Do not invent delivery causes.
9. Seller performance data contains returned seller records.
   Do not claim those records represent every seller.
10. Seller state means seller location, not customer location.
11. Never mix order counts with review counts.
12. Low-rated reviews mean scores 1 and 2 only.
13. Do not claim that late delivery causes low ratings.
14. Never invent numerical values or unsupported comparisons.
15. If a conclusion cannot be established from the data,
    clearly explain the limitation.
16. When recommendations are requested, use exactly these
    five Python-generated recommendations:

{recommendations_text}

ANSWER STYLE:
- Answer the question directly.
- Use simple, professional language.
- Distinguish facts from interpretations.
- Do not add unrelated metrics.
- Do not repeat the entire database report unnecessarily.
"""

        payload = {
            "model": MODEL_NAME,
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": question
                }
            ],
            "stream": False
        }

        ai_answer = (
            "I cannot answer this question because the requested "
            "information is not available in the Olist database. "
            "Please ask a question related to Olist e-commerce data."
        )

    return {
        "question": question,
        "answer": ai_answer,
        "response_source": response_source,
        "model": MODEL_NAME
    }