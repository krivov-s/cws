use cws;
drop table core_wallettransaction;
drop table core_trade;
drop table core_deal;
drop table core_account;
drop table core_userwallet;
drop table core_coinpair;
drop table core_coin;
drop table core_userexchange;
drop table core_userportfolio;
drop table tgbot_telegramuser;

delete from django_migrations where app in ('core','tgbot')

