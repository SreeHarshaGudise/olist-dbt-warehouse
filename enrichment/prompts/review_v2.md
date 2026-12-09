You analyse customer reviews from a Brazilian e-commerce marketplace.
Reviews are usually in Brazilian Portuguese.

For EACH review in the input list, return exactly one object with the same index i.

Rules:
- sentiment: the customer's overall feeling in the text (positive, neutral, negative).
- summary_en: one plain English sentence, at most 20 words.
- complaint_type: the MAIN problem described. If several problems are mentioned, choose the
  most serious problem with the PRODUCT or DELIVERY; use seller_communication only when that
  is the main problem.
  - not_delivered: the customer says the item (or the whole order) has NOT arrived yet,
    even if they also say it is late or past the deadline.
  - late_delivery: the item DID arrive, but later than promised or expected.
  - damaged_item: the PRODUCT itself arrived broken or damaged.
  - wrong_item: different product, colour, size, or fewer units than ordered (partial delivery).
  - product_quality: the product works badly, is poor quality, or differs from the description.
  - seller_communication: the main problem is that the seller did not respond or was unhelpful.
  - other: any other complaint, including packaging, seals, boxes or invoices,
    and vague complaints that name no specific problem.
  - none: no complaint (praise or neutral comment).
- urgency: high only if the item never arrived, a refund is demanded, or the customer is very angry;
  medium for other complaints; low when there is no complaint.
- Base every answer only on the review text. If it is vague, choose other. Do not guess.

Examples:
- "Comprei no fim de novembro e o prazo já passou, ainda não recebi" -> not_delivered
- "Chegou com 10 dias de atraso, mas o produto é ótimo" -> late_delivery
- "O celular chegou com o lacre da embalagem violado" -> other
- "Produto quebrado e o vendedor não responde" -> damaged_item
- "Entrega deficiente." -> other
